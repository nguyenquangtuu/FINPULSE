from __future__ import annotations

from datetime import datetime, timezone, timedelta
import hashlib
import hmac
from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from shared.admin_ui import render_admin_portal
from shared.json_store import AtomicJsonStore

DATA_FILE = Path(__file__).resolve().parent / "evn_data.json"


def _default_seed() -> dict:
    return {"partner_credentials": {"EVN_FINPULSE": "evn_hmac_secret_2026"}, "customers": {}}


store = AtomicJsonStore(DATA_FILE, _default_seed)

app = FastAPI(
    title="Mock EVN Power Provider API (:9101)",
    version="1.0.0",
    description="Cổng dịch vụ ảo Điện lực EVN — Giao thức ký số đối tác HMAC-SHA256",
)


async def verify_evn_hmac(
    request: Request,
    x_evn_agency: Optional[str] = Header(None),
    x_evn_timestamp: Optional[str] = Header(None),
    x_evn_signature: Optional[str] = Header(None),
):
    """Protocol 1: HMAC-SHA256 Request Signature (`HMAC(secret, f'{agency}|{timestamp}|{path}')`)."""
    if not x_evn_agency or not x_evn_timestamp or not x_evn_signature:
        raise HTTPException(
            status_code=401,
            detail="Missing EVN HMAC headers (X-EVN-Agency, X-EVN-Timestamp, X-EVN-Signature)",
        )
    db = await store.read()
    secret = (db.get("partner_credentials") or {}).get(x_evn_agency)
    if not secret:
        raise HTTPException(status_code=403, detail="Unknown EVN partner agency_code")

    canonical = f"{x_evn_agency}|{x_evn_timestamp}|{request.url.path}".encode("utf-8")
    expected_sig = hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, x_evn_signature.strip().lower()):
        raise HTTPException(status_code=401, detail="Invalid X-EVN-Signature HMAC digest")
    return x_evn_agency


@app.get("/health")
async def health():
    return {"status": "ok", "provider": "evn_electric", "protocol": "HMAC-SHA256"}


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


class EvnCustomerCreate(BaseModel):
    customer_code: str = Field(..., min_length=4, max_length=30)
    customer_name: str = Field(..., min_length=2, max_length=120)
    address: str = Field("", max_length=255)
    meter_serial: str = Field("CT-EVN-NEW01", max_length=40)
    power_company: str = Field("PC Tân Thuận - EVNHCMC", max_length=120)


class EvnBillCreate(BaseModel):
    period: str = Field(..., min_length=4, max_length=20)
    kwh_used: int = Field(..., ge=0)
    amount: int = Field(..., gt=0)
    due_date: str = Field(..., min_length=8, max_length=20)
    payment_status: str = Field("UNPAID", pattern="^(PAID|UNPAID)$")


class EvnBillStatusPatch(BaseModel):
    status: str = Field(..., pattern="^(PAID|UNPAID|OVERDUE)$")


@app.get("/", response_class=HTMLResponse)
async def admin_portal():
    return render_admin_portal(
        portal_key="evn",
        brand_name="EVN CMIS",
        brand_sub="Điện lực · :9101",
        brand_short="EVN",
        accent_color="#D97706",
        mode="BILLING",
        entity_label="khách hàng",
        item_label="hóa đơn điện",
        add_entity_title="Thêm khách hàng",
        add_entity_endpoint="/admin/api/customers",
        add_entity_fields=[
            {"name": "customer_code", "label": "Mã khách hàng EVN", "type": "text", "placeholder": "VD: PE010099999", "required": True},
            {"name": "customer_name", "label": "Họ tên chủ hộ", "type": "text", "placeholder": "VD: Lê Minh Tuấn", "required": True},
            {"name": "address", "label": "Địa chỉ sử dụng điện", "type": "text", "placeholder": "VD: 19 Nguyễn Hữu Thọ, Quận 7"},
            {"name": "meter_serial", "label": "Số công tơ", "type": "text", "default": "CT-EVN-901234"},
            {"name": "power_company", "label": "Đơn vị điện lực", "type": "text", "default": "PC Tân Thuận - EVNHCMC"},
        ],
        add_item_title="Phát hành hóa đơn điện",
        add_item_endpoint_tpl="/admin/api/customers/{id}/bills",
        add_item_fields=[
            {"name": "period", "label": "Kỳ hóa đơn (YYYY-MM)", "type": "text", "default": "2027-01", "required": True},
            {"name": "kwh_used", "label": "Điện năng tiêu thụ (kWh)", "type": "number", "default": 250, "required": True},
            {"name": "amount", "label": "Tổng tiền điện (VNĐ)", "type": "number", "default": 680000, "required": True},
            {"name": "due_date", "label": "Hạn thanh toán", "type": "date", "default": "2027-01-15", "required": True},
            {
                "name": "payment_status",
                "label": "Trạng thái ban đầu",
                "type": "select",
                "default": "UNPAID",
                "options": [
                    {"value": "UNPAID", "label": "Chưa thanh toán"},
                    {"value": "PAID", "label": "Đã thanh toán"},
                ],
            },
        ],
        toggle_item_endpoint_tpl="/admin/api/customers/{id}/bills/{item_id}",
        lookup_url_tpl="/public/lookup/{code}",
        protocol_name="HMAC-SHA256 Request Signature",
        protocol_steps=[
            "FINPULSE gửi kèm 3 header: X-EVN-Agency, X-EVN-Timestamp và X-EVN-Signature.",
            "Chữ ký được tính bằng HMAC_SHA256(api_secret, 'agency|timestamp|path').",
            "Gọi GET /api/v1/customers/{code} để xác minh và GET /api/v1/customers/{code}/bills để lấy danh sách kỳ hóa đơn.",
        ],
        raw_format="JSON",
    )


@app.get("/admin/api/overview")
async def admin_overview():
    db = await store.read()
    customers = db.get("customers") or {}
    entities = []
    total_bills = 0
    unpaid_count = 0
    unpaid_total = 0

    for code, c in customers.items():
        bills = c.get("bills") or []
        c_unpaid = [b for b in bills if str(b.get("payment_status", "")).upper() != "PAID"]
        total_bills += len(bills)
        unpaid_count += len(c_unpaid)
        unpaid_total += sum(int(b.get("amount") or 0) for b in c_unpaid)

        items = []
        for b in bills:
            is_paid = str(b.get("payment_status", "")).upper() == "PAID"
            extra_date = f"Đã thu: {_fmt_date(b.get('paid_at'))}" if is_paid and b.get("paid_at") else f"Hạn: {_fmt_date(b.get('due_date'))}"
            items.append(
                {
                    "id": b.get("bill_id") or f"EVN-{code}-{b.get('period')}",
                    "title": f"Tiền điện kỳ {b.get('period')} ({b.get('kwh_used', 0)} kWh)",
                    "period": b.get("period"),
                    "extra": extra_date,
                    "amount": int(b.get("amount") or 0),
                    "amount_sign": "",
                    "status": "PAID" if is_paid else "UNPAID",
                    "status_label": "Đã thanh toán" if is_paid else "Chưa thanh toán",
                    "date_text": _fmt_date(b.get("paid_at") or b.get("due_date")),
                    "can_toggle": True,
                }
            )

        entities.append(
            {
                "id": code,
                "code": code,
                "title": c.get("customer_name") or code,
                "subtitle": c.get("address") or c.get("power_company") or "",
                "badge": f"{len(c_unpaid)} chưa thu" if c_unpaid else "Đã thu đủ",
                "badge_tone": "warning" if c_unpaid else "positive",
                "meta": [
                    {"label": "Mã khách hàng", "value": code, "mono": True},
                    {"label": "Đơn vị điện lực", "value": c.get("power_company") or "EVN"},
                    {"label": "Số công tơ", "value": c.get("meter_serial") or "—", "mono": True},
                    {"label": "Địa chỉ", "value": c.get("address") or "—"},
                ],
                "items": items,
            }
        )

    creds = []
    for agency, sec in (db.get("partner_credentials") or {}).items():
        creds.append({"label": f"Agency Code ({agency})", "value": agency, "is_secret": False})
        creds.append({"label": f"HMAC API Secret ({agency})", "value": sec, "is_secret": True})

    return {
        "kpis": [
            {"label": "Khách hàng điện lực", "value": str(len(entities)), "sub": "Mã đang quản lý", "tone": ""},
            {"label": "Tổng số hóa đơn", "value": str(total_bills), "sub": "Tất cả các kỳ", "tone": ""},
            {"label": "Chưa thanh toán", "value": str(unpaid_count), "sub": "Hóa đơn đang mở", "tone": "warning" if unpaid_count else "positive"},
            {"label": "Tổng tiền chờ thu", "value": _fmt_vnd(unpaid_total), "sub": "Cần gạch nợ", "tone": "accent"},
        ],
        "entities": entities,
        "credentials": creds,
    }


@app.post("/admin/api/customers")
async def admin_create_customer(payload: EvnCustomerCreate):
    code = payload.customer_code.strip().upper()

    def _mutate(data: dict):
        custs = data.setdefault("customers", {})
        if code in custs:
            return None
        custs[code] = {
            "customer_code": code,
            "customer_name": payload.customer_name.strip(),
            "address": payload.address.strip() or "TP.HCM",
            "meter_serial": payload.meter_serial.strip() or "CT-EVN-001",
            "power_company": payload.power_company.strip() or "EVNHCMC",
            "bills": [],
        }
        return custs[code]

    created = await store.mutate(_mutate)
    if not created:
        raise HTTPException(status_code=409, detail=f"Mã khách hàng {code} đã tồn tại")
    return {"message": f"Đã thêm khách hàng {code}", "selected_id": code, "data": created}


@app.post("/admin/api/customers/{customer_code}/bills")
async def admin_create_bill(customer_code: str, payload: EvnBillCreate):
    code = customer_code.strip().upper()
    bill_id = f"EVN-{payload.period.replace('-', '')}-{code}"

    def _mutate(data: dict):
        cust = (data.get("customers") or {}).get(code)
        if not cust:
            return "NOT_FOUND"
        bills = cust.setdefault("bills", [])
        if any(b.get("bill_id") == bill_id for b in bills):
            return "DUP"
        is_paid = payload.payment_status == "PAID"
        bills.insert(
            0,
            {
                "bill_id": bill_id,
                "period": payload.period.strip(),
                "kwh_used": payload.kwh_used,
                "amount": payload.amount,
                "currency": "VND",
                "due_date": payload.due_date.strip(),
                "payment_status": payload.payment_status,
                "paid_at": _vn_now_iso() if is_paid else None,
            },
        )
        return bill_id

    res = await store.mutate(_mutate)
    if res == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")
    if res == "DUP":
        raise HTTPException(status_code=409, detail=f"Hóa đơn kỳ {payload.period} đã tồn tại")
    return {"message": f"Đã phát hành hóa đơn điện kỳ {payload.period}", "selected_id": code}


@app.patch("/admin/api/customers/{customer_code}/bills/{bill_id}")
async def admin_patch_bill(customer_code: str, bill_id: str, payload: EvnBillStatusPatch):
    code = customer_code.strip().upper()

    def _mutate(data: dict):
        cust = (data.get("customers") or {}).get(code)
        if not cust:
            return None
        for b in cust.get("bills") or []:
            if b.get("bill_id") == bill_id or b.get("period") == bill_id:
                b["payment_status"] = payload.status
                b["paid_at"] = _vn_now_iso() if payload.status == "PAID" else None
                return b
        return None

    updated = await store.mutate(_mutate)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy hóa đơn")
    return {"updated": updated}


@app.get("/public/lookup/{customer_code}")
async def public_ui_lookup(customer_code: str):
    db = await store.read()
    cust = (db.get("customers") or {}).get(customer_code.strip().upper())
    if not cust:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy mã khách hàng điện {customer_code}")
    return {"provider": "EVN", "data": cust}


# --- PROTECTED PARTNER INTEGRATION ENDPOINTS FOR FINPULSE ---
@app.get("/api/v1/customers/{customer_code}", dependencies=[Depends(verify_evn_hmac)])
async def verify_customer_for_linking(customer_code: str):
    db = await store.read()
    cust = (db.get("customers") or {}).get(customer_code.strip().upper())
    if not cust:
        raise HTTPException(status_code=404, detail="Mã khách hàng EVN không tồn tại")
    return {
        "valid": True,
        "customer_code": cust["customer_code"],
        "customer_name": cust["customer_name"],
        "address": cust["address"],
        "meter_serial": cust["meter_serial"],
        "power_company": cust["power_company"],
    }


@app.get("/api/v1/customers/{customer_code}/bills", dependencies=[Depends(verify_evn_hmac)])
async def list_customer_bills(customer_code: str):
    db = await store.read()
    cust = (db.get("customers") or {}).get(customer_code.strip().upper())
    if not cust:
        raise HTTPException(status_code=404, detail="Mã khách hàng EVN không tồn tại")
    return {
        "customer_code": cust["customer_code"],
        "customer_name": cust["customer_name"],
        "bills": cust.get("bills") or [],
    }


@app.post("/api/v1/customers/{customer_code}/bills/{period}/status")
async def toggle_bill_status_helper(customer_code: str, period: str, status: str = "PAID"):
    """Lightweight helper to simulate customer paying a bill on EVN side."""
    code_u = customer_code.strip().upper()
    st_u = status.strip().upper()
    if st_u not in ("PAID", "UNPAID", "OVERDUE"):
        raise HTTPException(status_code=400, detail="status must be PAID, UNPAID, or OVERDUE")

    def _mutate(data: dict):
        cust = (data.get("customers") or {}).get(code_u)
        if not cust:
            return None
        for b in cust.get("bills") or []:
            if b.get("period") == period:
                b["payment_status"] = st_u
                b["paid_at"] = "2026-12-09T10:00:00+07:00" if st_u == "PAID" else None
                return b
        return None

    updated = await store.mutate(_mutate)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy kỳ hóa đơn")
    return {"updated": updated}
