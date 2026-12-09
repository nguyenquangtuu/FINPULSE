from __future__ import annotations

import base64
from pathlib import Path
import secrets
import time
from typing import Dict, Optional
import urllib.parse
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from shared.json_store import AtomicJsonStore
from shared.lookup_ui import render_lookup_page

DATA_FILE = Path(__file__).resolve().parent / "fpt_data.json"


def _default_seed() -> dict:
    return {"oauth_clients": {"fpt_finpulse_client": "fpt_oauth_secret_2026"}, "contracts": {}}


store = AtomicJsonStore(DATA_FILE, _default_seed)

# Lightweight in-memory OAuth2 access token store (token -> expiry epoch)
_ISSUED_TOKENS: Dict[str, float] = {}

app = FastAPI(
    title="Mock FPT Telecom ISP Provider API (:9103)",
    version="1.0.0",
    description="Cổng dịch vụ ảo Viễn thông FPT / ISP — Giao thức OAuth2 Client Credentials (Bearer Token)",
)


@app.get("/health")
async def health():
    return {"status": "ok", "provider": "fpt_internet", "protocol": "OAuth2 Client Credentials"}


@app.get("/", response_class=HTMLResponse)
async def lookup_ui():
    db = await store.read()
    samples = [
        (code, f"{info.get('subscriber_name', code)} - {info.get('isp_name', 'ISP')}")
        for code, info in (db.get("contracts") or {}).items()
    ]
    return render_lookup_page(
        provider_name="Internet & Truyền hình FPT / ISP (Mock Provider :9103)",
        subtitle="Tra cứu hợp đồng cước viễn thông băng thông rộng & lịch sử thanh toán cước",
        protocol_badge="Giao thức 3: OAuth2 Bearer Token",
        accent_color="#EA580C",
        input_label="Mã Hợp đồng Viễn thông (SGN... / HN...)",
        input_placeholder="VD: SGN829104",
        sample_items=samples,
        lookup_url_template="/public/lookup/{code}",
        protocol_hint="Bước 1: POST /oauth/token (client_id=fpt_finpulse_client, client_secret=fpt_oauth_secret_2026) -> Bước 2: Authorization: Bearer <access_token>",
    )


@app.get("/public/lookup/{contract_code}")
async def public_ui_lookup(contract_code: str):
    db = await store.read()
    rec = (db.get("contracts") or {}).get(contract_code.strip().upper())
    if not rec:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy hợp đồng Internet {contract_code}")
    return {"provider": "FPT_ISP", "data": rec}


@app.post("/oauth/token")
async def issue_oauth_token(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    """Supports HTTP Basic Auth, application/x-www-form-urlencoded, AND application/json without extra multipart deps."""
    cid: Optional[str] = None
    csec: Optional[str] = None

    if authorization and authorization.startswith("Basic "):
        try:
            decoded = base64.b64decode(authorization.split(" ", 1)[1]).decode("utf-8")
            if ":" in decoded:
                cid, csec = decoded.split(":", 1)
        except Exception:
            pass

    if not cid or not csec:
        raw_body = (await request.body()).decode("utf-8", errors="ignore").strip()
        ctype = (request.headers.get("content-type") or "").lower()
        if raw_body:
            if "application/json" in ctype or raw_body.startswith("{"):
                import json

                try:
                    parsed = json.loads(raw_body)
                    cid = cid or parsed.get("client_id")
                    csec = csec or parsed.get("client_secret")
                except Exception:
                    pass
            else:
                qs = urllib.parse.parse_qs(raw_body)
                cid = cid or (qs.get("client_id") or [None])[0]
                csec = csec or (qs.get("client_secret") or [None])[0]

    db = await store.read()
    expected = (db.get("oauth_clients") or {}).get(cid or "")
    if not expected or expected != (csec or ""):
        raise HTTPException(status_code=401, detail="Invalid OAuth2 client_id or client_secret")

    token = f"fpt_at_{secrets.token_urlsafe(24)}"
    now = time.time()
    # Prune expired tokens
    expired = [k for k, exp in _ISSUED_TOKENS.items() if exp < now]
    for k in expired:
        _ISSUED_TOKENS.pop(k, None)
    _ISSUED_TOKENS[token] = now + 3600
    return {"access_token": token, "token_type": "Bearer", "expires_in": 3600}


async def verify_oauth_bearer(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing OAuth2 Bearer token")
    tok = authorization.split(" ", 1)[1].strip()
    exp = _ISSUED_TOKENS.get(tok)
    if not exp or exp < time.time():
        raise HTTPException(status_code=401, detail="Invalid or expired OAuth2 access_token")
    return tok


# --- PROTECTED PARTNER INTEGRATION ENDPOINTS FOR FINPULSE ---
@app.get("/api/v2/contracts/{contract_code}", dependencies=[Depends(verify_oauth_bearer)])
async def verify_contract_for_linking(contract_code: str):
    db = await store.read()
    rec = (db.get("contracts") or {}).get(contract_code.strip().upper())
    if not rec:
        raise HTTPException(status_code=404, detail="Mã hợp đồng Internet không tồn tại")
    return {
        "contract_code": rec["contract_code"],
        "subscriber_name": rec["subscriber_name"],
        "isp_name": rec["isp_name"],
        "plan_name": rec["plan_name"],
        "monthly_fee": rec["monthly_fee"],
    }


@app.get("/api/v2/contracts/{contract_code}/invoices", dependencies=[Depends(verify_oauth_bearer)])
async def list_contract_invoices(contract_code: str):
    db = await store.read()
    rec = (db.get("contracts") or {}).get(contract_code.strip().upper())
    if not rec:
        raise HTTPException(status_code=404, detail="Mã hợp đồng Internet không tồn tại")
    return {
        "contract_code": rec["contract_code"],
        "subscriber_name": rec["subscriber_name"],
        "invoices": rec.get("invoices") or [],
    }
