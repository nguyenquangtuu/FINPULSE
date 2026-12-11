from __future__ import annotations

import base64
from datetime import datetime, timezone, timedelta
from pathlib import Path
import secrets
import time
from typing import Dict, Optional
import urllib.parse
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from shared.admin_ui import render_admin_portal
from shared.json_store import AtomicJsonStore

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


def _vn_now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=7))).replace(microsecond=0).isoformat()


def _fmt_date(raw: Optional[str]) -> str:
    s = str(raw or "")
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        y, m, d = s[:10].split("-")
        return f"{d}/{m}/{y}"
    return s


def _fmt_vnd(n: float) -> str:
    return f"{int(round(float(n or 0))):,}".replace(",", ".") + " ₫"


class FptContractCreate(BaseModel):
    contract_code: str = Field(..., min_length=4, max_length=30)
    subscriber_name: str = Field(..., min_length=2, max_length=120)
    isp_name: str = Field("FPT Telecom", max_length=80)
    plan_name: str = Field("Internet Cáp quang Sky 1Gbps", max_length=160)
    monthly_fee: int = Field(295000, gt=0)


class FptInvoiceCreate(BaseModel):
    billing_month: str = Field(..., min_length=4, max_length=20)
    amount: int = Field(..., gt=0)
    due_date: str = Field(..., min_length=8, max_length=20)
    status: str = Field("OPEN", pattern="^(OPEN|PAID)$")


class FptInvoiceStatusPatch(BaseModel):
    status: str = Field(..., pattern="^(PAID|UNPAID|OPEN)$")


@app.get("/", response_class=HTMLResponse)
async def admin_portal():
    return render_admin_portal(
        portal_key="fpt",
        brand_name="FPT Telecom CRM",
        brand_sub="Viễn thông · :9103",
        brand_short="FPT",
        accent_color="#EA580C",
        mode="BILLING",
        entity_label="hợp đồng",
        item_label="hóa đơn cước",
        add_entity_title="Thêm hợp đồng",
        add_entity_endpoint="/admin/api/contracts",
        add_entity_fields=[
            {"name": "contract_code", "label": "Mã hợp đồng (SGN / HN...)", "type": "text", "placeholder": "VD: SGN901234", "required": True},
            {"name": "subscriber_name", "label": "Tên chủ thuê bao", "type": "text", "placeholder": "VD: Võ Minh Khôi", "required": True},
            {"name": "isp_name", "label": "Nhà cung cấp", "type": "text", "default": "FPT Telecom"},
            {"name": "plan_name", "label": "Gói cước đăng ký", "type": "text", "default": "Internet Cáp quang Sky 1Gbps + FPT Play"},
            {"name": "monthly_fee", "label": "Cước hàng tháng (VNĐ)", "type": "number", "default": 295000, "required": True},
        ],
        add_item_title="Phát hành hóa đơn cước",
        add_item_endpoint_tpl="/admin/api/contracts/{id}/invoices",
        add_item_fields=[
            {"name": "billing_month", "label": "Kỳ cước (YYYY-MM)", "type": "text", "default": "2027-01", "required": True},
            {"name": "amount", "label": "Số tiền cước (VNĐ)", "type": "number", "default": 295000, "required": True},
            {"name": "due_date", "label": "Hạn thanh toán", "type": "date", "default": "2027-01-15", "required": True},
            {
                "name": "status",
                "label": "Trạng thái ban đầu",
                "type": "select",
                "default": "OPEN",
                "options": [
                    {"value": "OPEN", "label": "Chưa thanh toán (OPEN)"},
                    {"value": "PAID", "label": "Đã thanh toán (PAID)"},
                ],
            },
        ],
        toggle_item_endpoint_tpl="/admin/api/contracts/{id}/invoices/{item_id}",
        lookup_url_tpl="/public/lookup/{code}",
        protocol_name="OAuth2 Client Credentials (Bearer Token)",
        protocol_steps=[
            "FINPULSE gọi POST /oauth/token với client_id và client_secret để đổi lấy access_token (hạn 3600 giây).",
            "Gửi header Authorization: Bearer <access_token> cho mọi truy vấn hợp đồng.",
            "Gọi GET /api/v2/contracts/{code} để xác minh và GET /api/v2/contracts/{code}/invoices để đồng bộ cước.",
        ],
        raw_format="JSON",
    )


@app.get("/admin/api/overview")
async def admin_overview():
    db = await store.read()
    contracts = db.get("contracts") or {}
    entities = []
    total_invoices = 0
    unpaid_count = 0
    unpaid_total = 0

    for code, c in contracts.items():
        invs = c.get("invoices") or []
        c_unpaid = [i for i in invs if str(i.get("status", "")).upper() != "PAID"]
        total_invoices += len(invs)
        unpaid_count += len(c_unpaid)
        unpaid_total += sum(int(i.get("amount") or 0) for i in c_unpaid)

        items = []
        for inv in invs:
            is_paid = str(inv.get("status", "")).upper() == "PAID"
            extra_date = f"Đã thu: {_fmt_date(inv.get('settled_at'))}" if is_paid and inv.get("settled_at") else f"Hạn: {_fmt_date(inv.get('due_date'))}"
            items.append(
                {
                    "id": inv.get("invoice_no") or f"FPT-{code}-{inv.get('billing_month')}",
                    "title": f"Cước Internet kỳ {inv.get('billing_month')}",
                    "period": inv.get("billing_month"),
                    "extra": extra_date,
                    "amount": int(inv.get("amount") or 0),
                    "amount_sign": "",
                    "status": "PAID" if is_paid else "UNPAID",
                    "status_label": "Đã thanh toán" if is_paid else "Chưa thanh toán",
                    "date_text": _fmt_date(inv.get("settled_at") or inv.get("due_date")),
                    "can_toggle": True,
                }
            )

        entities.append(
            {
                "id": code,
                "code": code,
                "title": c.get("subscriber_name") or code,
                "subtitle": f"{c.get('isp_name', 'ISP')} · {c.get('plan_name', '')}",
                "badge": f"{len(c_unpaid)} chưa thu" if c_unpaid else "Đã thu đủ",
                "badge_tone": "warning" if c_unpaid else "positive",
                "meta": [
                    {"label": "Mã hợp đồng", "value": code, "mono": True},
                    {"label": "Nhà cung cấp", "value": c.get("isp_name") or "FPT Telecom"},
                    {"label": "Gói cước", "value": c.get("plan_name") or "—"},
                    {"label": "Cước hàng tháng", "value": _fmt_vnd(c.get("monthly_fee") or 0)},
                ],
                "items": items,
            }
        )

    creds = []
    for cid, csec in (db.get("oauth_clients") or {}).items():
        creds.append({"label": "OAuth2 Client ID", "value": cid, "is_secret": False})
        creds.append({"label": "OAuth2 Client Secret", "value": csec, "is_secret": True})

    return {
        "kpis": [
            {"label": "Hợp đồng thuê bao", "value": str(len(entities)), "sub": "Đang hoạt động", "tone": ""},
            {"label": "Tổng hóa đơn cước", "value": str(total_invoices), "sub": "Tất cả các kỳ", "tone": ""},
            {"label": "Chưa thanh toán", "value": str(unpaid_count), "sub": "Hóa đơn OPEN", "tone": "warning" if unpaid_count else "positive"},
            {"label": "Tổng cước chờ thu", "value": _fmt_vnd(unpaid_total), "sub": "Cần gạch nợ", "tone": "accent"},
        ],
        "entities": entities,
        "credentials": creds,
    }


@app.post("/admin/api/contracts")
async def admin_create_contract(payload: FptContractCreate):
    code = payload.contract_code.strip().upper()

    def _mutate(data: dict):
        contracts = data.setdefault("contracts", {})
        if code in contracts:
            return None
        contracts[code] = {
            "contract_code": code,
            "subscriber_name": payload.subscriber_name.strip(),
            "isp_name": payload.isp_name.strip() or "FPT Telecom",
            "plan_name": payload.plan_name.strip() or "Internet Cáp quang",
            "monthly_fee": payload.monthly_fee,
            "invoices": [],
        }
        return contracts[code]

    created = await store.mutate(_mutate)
    if not created:
        raise HTTPException(status_code=409, detail=f"Mã hợp đồng {code} đã tồn tại")
    return {"message": f"Đã thêm hợp đồng {code}", "selected_id": code, "data": created}


@app.post("/admin/api/contracts/{contract_code}/invoices")
async def admin_create_invoice(contract_code: str, payload: FptInvoiceCreate):
    code = contract_code.strip().upper()
    inv_no = f"FPT-{payload.billing_month.replace('-', '')}-{code}"

    def _mutate(data: dict):
        rec = (data.get("contracts") or {}).get(code)
        if not rec:
            return "NOT_FOUND"
        invs = rec.setdefault("invoices", [])
        if any(i.get("invoice_no") == inv_no for i in invs):
            return "DUP"
        is_paid = payload.status == "PAID"
        invs.insert(
            0,
            {
                "invoice_no": inv_no,
                "billing_month": payload.billing_month.strip(),
                "amount": payload.amount,
                "due_date": payload.due_date.strip(),
                "status": payload.status,
                "settled_at": _vn_now_iso() if is_paid else None,
            },
        )
        return inv_no

    res = await store.mutate(_mutate)
    if res == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="Không tìm thấy hợp đồng")
    if res == "DUP":
        raise HTTPException(status_code=409, detail=f"Hóa đơn kỳ {payload.billing_month} đã tồn tại")
    return {"message": f"Đã phát hành hóa đơn cước kỳ {payload.billing_month}", "selected_id": code}


@app.patch("/admin/api/contracts/{contract_code}/invoices/{invoice_no}")
async def admin_patch_invoice(contract_code: str, invoice_no: str, payload: FptInvoiceStatusPatch):
    code = contract_code.strip().upper()
    target = "PAID" if payload.status == "PAID" else "OPEN"

    def _mutate(data: dict):
        rec = (data.get("contracts") or {}).get(code)
        if not rec:
            return None
        for inv in rec.get("invoices") or []:
            if inv.get("invoice_no") == invoice_no:
                inv["status"] = target
                inv["settled_at"] = _vn_now_iso() if target == "PAID" else None
                return inv
        return None

    updated = await store.mutate(_mutate)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy hóa đơn cước")
    return {"updated": updated}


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
