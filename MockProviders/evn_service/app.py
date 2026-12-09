from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from shared.json_store import AtomicJsonStore
from shared.lookup_ui import render_lookup_page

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


@app.get("/", response_class=HTMLResponse)
async def lookup_ui():
    db = await store.read()
    samples = [
        (code, info.get("customer_name", code))
        for code, info in (db.get("customers") or {}).items()
    ]
    return render_lookup_page(
        provider_name="Điện lực EVN (Mock Provider :9101)",
        subtitle="Tra cứu thông tin khách hàng điện lực & trạng thái thanh toán hóa đơn hàng tháng",
        protocol_badge="Giao thức 1: HMAC-SHA256 Signature",
        accent_color="#D97706",
        input_label="Mã khách hàng Điện lực (PE / PD / PA...)",
        input_placeholder="VD: PE010029384",
        sample_items=samples,
        lookup_url_template="/public/lookup/{code}",
        protocol_hint="Headers: X-EVN-Agency: EVN_FINPULSE | X-EVN-Timestamp | X-EVN-Signature = HMAC_SHA256(api_secret, 'agency|timestamp|path')",
    )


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
