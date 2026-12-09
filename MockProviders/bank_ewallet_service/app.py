from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from shared.json_store import AtomicJsonStore
from shared.lookup_ui import render_lookup_page

DATA_FILE = Path(__file__).resolve().parent / "bank_data.json"


def _default_seed() -> dict:
    return {"partner_keys": ["openbank_partner_secret_2026"], "issued_account_tokens": {}, "accounts": {}}


store = AtomicJsonStore(DATA_FILE, _default_seed)

app = FastAPI(
    title="Mock OpenBank & E-Wallet Provider API (:9104)",
    version="1.0.0",
    description="Cổng dịch vụ ảo Ngân hàng (MB, VCB, ACB) & Ví điện tử (MoMo, ZaloPay) — Giao thức Partner Key + Account Link Token",
)


class VerifyLinkPayload(BaseModel):
    provider_code: str = Field(..., min_length=2, max_length=20)
    account_number: str = Field(..., min_length=3, max_length=40)


def _derive_deterministic_account_token(account_key: str) -> str:
    digest = hashlib.sha256(f"finpulse-acct-tok:{account_key}".encode("utf-8")).hexdigest()[:32]
    return f"ob_acct_{digest}"


async def verify_partner_key(x_partner_key: Optional[str] = Header(None)):
    if not x_partner_key:
        raise HTTPException(status_code=401, detail="Missing X-Partner-Key header")
    db = await store.read()
    if x_partner_key.strip() not in (db.get("partner_keys") or []):
        raise HTTPException(status_code=403, detail="Invalid X-Partner-Key")
    return True


@app.get("/health")
async def health():
    return {"status": "ok", "provider": "openbank_ewallet", "protocol": "Partner-Key + Account-Token"}


@app.get("/", response_class=HTMLResponse)
async def lookup_ui():
    db = await store.read()
    samples = [
        (key, f"{acc.get('provider_name', key)} - {acc.get('account_holder', '')}")
        for key, acc in (db.get("accounts") or {}).items()
    ]
    return render_lookup_page(
        provider_name="OpenBank & Ví Điện Tử Ảo (Mock Provider :9104)",
        subtitle="Tra cứu số dư & sao kê tài khoản mẫu cho MBBank, Vietcombank, ACB, MoMo, ZaloPay",
        protocol_badge="Giao thức 4: Partner Key + Account Token",
        accent_color="#2563EB",
        input_label="Mã Tài khoản theo cú pháp MÃ_HÃNG:SỐ_TK (VD: MB:0987654321 hoặc MOMO:0901234567)",
        input_placeholder="VD: MB:0987654321",
        sample_items=samples,
        lookup_url_template="/public/lookup/{code}",
        protocol_hint="Bước 1: POST /api/v2/accounts/verify-link (Header X-Partner-Key: openbank_partner_secret_2026) -> Bước 2: GET /api/v2/accounts/transactions (Header X-Account-Token)",
    )


@app.get("/public/lookup/{composite_key}")
async def public_ui_lookup(composite_key: str):
    key = composite_key.strip().upper()
    db = await store.read()
    accounts = db.get("accounts") or {}
    rec = accounts.get(key)
    if not rec:
        # Also allow searching by plain account_number without prefix
        rec = next((v for v in accounts.values() if v.get("account_number") == key), None)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy tài khoản ngân hàng/ví {composite_key}")
    return {"provider": "OPENBANK_EWALLET", "data": rec}


# --- PROTECTED PARTNER INTEGRATION ENDPOINTS FOR FINPULSE ---
@app.post("/api/v2/accounts/verify-link", dependencies=[Depends(verify_partner_key)])
async def verify_and_link_account(payload: VerifyLinkPayload):
    pcode = payload.provider_code.strip().upper()
    acc_num = payload.account_number.strip()
    account_key = f"{pcode}:{acc_num}"

    db = await store.read()
    rec = (db.get("accounts") or {}).get(account_key)
    if not rec:
        raise HTTPException(
            status_code=404,
            detail=f"Không tìm thấy tài khoản {acc_num} tại {pcode} trên hệ thống giả lập",
        )

    account_token = _derive_deterministic_account_token(account_key)

    def _save_token(data: dict):
        data.setdefault("issued_account_tokens", {})[account_token] = account_key

    await store.mutate(_save_token)
    return {
        "linked": True,
        "provider_code": rec["provider_code"],
        "provider_name": rec["provider_name"],
        "account_number": rec["account_number"],
        "account_holder": rec["account_holder"],
        "balance": rec["balance"],
        "currency": rec["currency"],
        "account_access_token": account_token,
    }


@app.get("/api/v2/accounts/transactions")
async def fetch_account_transactions(
    x_account_token: Optional[str] = Header(None),
    since_tx_id: Optional[str] = Query(None),
):
    if not x_account_token:
        raise HTTPException(status_code=401, detail="Missing X-Account-Token header")
    db = await store.read()
    account_key = (db.get("issued_account_tokens") or {}).get(x_account_token.strip())
    if not account_key:
        # Check deterministic match so restarts never invalidate already-linked accounts
        for k in (db.get("accounts") or {}).keys():
            if _derive_deterministic_account_token(k) == x_account_token.strip():
                account_key = k
                break
    if not account_key:
        raise HTTPException(status_code=403, detail="Invalid X-Account-Token")

    rec = (db.get("accounts") or {}).get(account_key)
    if not rec:
        raise HTTPException(status_code=404, detail="Account record not found")

    txs = rec.get("transactions") or []
    if since_tx_id:
        filtered = []
        for tx in txs:
            if tx.get("tx_id") == since_tx_id:
                break
            filtered.append(tx)
        txs = filtered

    return {
        "provider_code": rec["provider_code"],
        "account_number": rec["account_number"],
        "balance": rec["balance"],
        "currency": rec["currency"],
        "transactions": txs,
    }
