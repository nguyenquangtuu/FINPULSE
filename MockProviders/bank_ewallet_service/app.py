from __future__ import annotations

from datetime import datetime, timezone, timedelta
import hashlib
from pathlib import Path
import secrets
from typing import Optional
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from shared.admin_ui import render_admin_portal
from shared.json_store import AtomicJsonStore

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


def _vn_now_iso() -> str:
    return datetime.now(timezone(timedelta(hours=7))).replace(microsecond=0).isoformat()


def _fmt_dt(raw: Optional[str]) -> str:
    s = str(raw or "")
    if len(s) >= 16 and s[4] == "-" and s[7] == "-":
        y, m, d = s[:10].split("-")
        hm = s[11:16]
        return f"{hm}, {d}/{m}/{y}"
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        y, m, d = s[:10].split("-")
        return f"{d}/{m}/{y}"
    return s


def _fmt_vnd(n: float) -> str:
    return f"{int(round(float(n or 0))):,}".replace(",", ".") + " ₫"


class BankAccountCreate(BaseModel):
    provider_code: str = Field(..., min_length=2, max_length=20)
    provider_name: str = Field("", max_length=80)
    account_number: str = Field(..., min_length=4, max_length=32)
    account_holder: str = Field(..., min_length=2, max_length=120)
    balance: int = Field(0, ge=0)


class BankTxCreate(BaseModel):
    type: str = Field("EXPENSE", pattern="^(INCOME|EXPENSE)$")
    amount: int = Field(..., gt=0)
    content: str = Field(..., min_length=2, max_length=200)


PROVIDER_NAMES = {
    "MB": "MBBank",
    "VCB": "Vietcombank",
    "ACB": "ACB",
    "TCB": "Techcombank",
    "BIDV": "BIDV",
    "MOMO": "Ví MoMo",
    "ZALOPAY": "Ví ZaloPay",
}


@app.get("/", response_class=HTMLResponse)
async def admin_portal():
    return render_admin_portal(
        portal_key="openbank",
        brand_name="OpenBank Core",
        brand_sub="Ngân hàng & Ví · :9104",
        brand_short="OB",
        accent_color="#2563EB",
        mode="BANKING",
        entity_label="tài khoản",
        item_label="giao dịch",
        add_entity_title="Thêm tài khoản",
        add_entity_endpoint="/admin/api/accounts",
        add_entity_fields=[
            {
                "name": "provider_code",
                "label": "Ngân hàng / Ví điện tử",
                "type": "select",
                "default": "MB",
                "options": [
                    {"value": "MB", "label": "MBBank (MB)"},
                    {"value": "VCB", "label": "Vietcombank (VCB)"},
                    {"value": "ACB", "label": "ACB"},
                    {"value": "TCB", "label": "Techcombank (TCB)"},
                    {"value": "BIDV", "label": "BIDV"},
                    {"value": "MOMO", "label": "Ví MoMo (MOMO)"},
                    {"value": "ZALOPAY", "label": "Ví ZaloPay (ZALOPAY)"},
                ],
                "required": True,
            },
            {"name": "account_number", "label": "Số tài khoản / SĐT ví", "type": "text", "placeholder": "VD: 0987654321", "required": True},
            {"name": "account_holder", "label": "Tên chủ tài khoản", "type": "text", "placeholder": "VD: NGUYEN MINH QUAN", "required": True},
            {"name": "balance", "label": "Số dư ban đầu (VNĐ)", "type": "number", "default": 5000000, "required": True},
        ],
        add_item_title="Tạo giao dịch Thu/Chi",
        add_item_endpoint_tpl="/admin/api/accounts/{id}/transactions",
        add_item_fields=[
            {
                "name": "type",
                "label": "Loại giao dịch",
                "type": "select",
                "default": "EXPENSE",
                "options": [
                    {"value": "EXPENSE", "label": "Chi tiền / Thanh toán (EXPENSE)"},
                    {"value": "INCOME", "label": "Nhận tiền / Ghi có (INCOME)"},
                ],
                "required": True,
            },
            {"name": "amount", "label": "Số tiền (VNĐ)", "type": "number", "default": 120000, "required": True},
            {"name": "content", "label": "Nội dung giao dịch", "type": "text", "placeholder": "VD: THANH TOAN HIGHLANDS COFFEE", "required": True},
        ],
        toggle_item_endpoint_tpl=None,
        lookup_url_tpl="/public/lookup/{code}",
        protocol_name="Partner Key + Account Access Token",
        protocol_steps=[
            "FINPULSE gọi POST /api/v2/accounts/verify-link kèm header X-Partner-Key để xác minh tài khoản và nhận account_access_token.",
            "Token tài khoản được mã hóa lưu trong integration_connections.",
            "Khi đồng bộ, FINPULSE gọi GET /api/v2/accounts/transactions kèm header X-Account-Token để lấy số dư và sao kê mới nhất.",
        ],
        raw_format="JSON",
    )


@app.get("/admin/api/overview")
async def admin_overview():
    db = await store.read()
    accounts = db.get("accounts") or {}
    issued_tokens = db.get("issued_account_tokens") or {}
    linked_keys = set(issued_tokens.values())

    entities = []
    total_txs = 0
    total_balance = 0

    for key, acc in accounts.items():
        txs = acc.get("transactions") or []
        bal = int(acc.get("balance") or 0)
        total_txs += len(txs)
        total_balance += bal

        items = []
        for tx in txs:
            is_income = str(tx.get("type", "")).upper() == "INCOME"
            items.append(
                {
                    "id": tx.get("tx_id") or "TX",
                    "title": tx.get("content") or "Giao dịch",
                    "period": "",
                    "extra": "",
                    "amount": int(tx.get("amount") or 0),
                    "amount_sign": "+" if is_income else "-",
                    "status": "INCOME" if is_income else "EXPENSE",
                    "status_label": "Thu (Ghi có)" if is_income else "Chi (Ghi nợ)",
                    "date_text": _fmt_dt(tx.get("occurred_at")),
                    "can_toggle": False,
                }
            )

        is_linked = key in linked_keys
        entities.append(
            {
                "id": key,
                "code": key,
                "title": f"{acc.get('provider_name', acc.get('provider_code', ''))} — {acc.get('account_holder', '')}",
                "subtitle": f"STK: {acc.get('account_number', '')} · {len(txs)} giao dịch",
                "badge": _fmt_vnd(bal),
                "badge_tone": "accent",
                "meta": [
                    {"label": "Tổ chức", "value": f"{acc.get('provider_name', '')} ({acc.get('provider_code', '')})"},
                    {"label": "Số tài khoản / SĐT", "value": acc.get("account_number") or "—", "mono": True},
                    {"label": "Chủ tài khoản", "value": acc.get("account_holder") or "—"},
                    {"label": "Số dư hiện tại", "value": _fmt_vnd(bal)},
                    {"label": "Trạng thái OpenAPI", "value": "Đã cấp Account Token" if is_linked else "Chưa liên kết"},
                ],
                "items": items,
            }
        )

    creds = [
        {"label": f"X-Partner-Key #{idx + 1}", "value": pk, "is_secret": True}
        for idx, pk in enumerate(db.get("partner_keys") or [])
    ]

    return {
        "kpis": [
            {"label": "Tài khoản ngân hàng & ví", "value": str(len(entities)), "sub": "Đang quản lý", "tone": ""},
            {"label": "Tổng giao dịch sao kê", "value": str(total_txs), "sub": "Sẵn sàng đồng bộ", "tone": ""},
            {"label": "Tổng số dư khả dụng", "value": _fmt_vnd(total_balance), "sub": "Tất cả tài khoản", "tone": "positive"},
            {"label": "Đã cấp Account Token", "value": str(len(linked_keys)), "sub": "Đang kết nối FINPULSE", "tone": "accent"},
        ],
        "entities": entities,
        "credentials": creds,
    }


@app.post("/admin/api/accounts")
async def admin_create_account(payload: BankAccountCreate):
    pcode = payload.provider_code.strip().upper()
    acc_num = payload.account_number.strip()
    key = f"{pcode}:{acc_num}"
    pname = payload.provider_name.strip() or PROVIDER_NAMES.get(pcode, pcode)

    def _mutate(data: dict):
        accounts = data.setdefault("accounts", {})
        if key in accounts:
            return None
        accounts[key] = {
            "provider_code": pcode,
            "provider_name": pname,
            "account_number": acc_num,
            "account_holder": payload.account_holder.strip(),
            "balance": payload.balance,
            "currency": "VND",
            "transactions": [],
        }
        return accounts[key]

    created = await store.mutate(_mutate)
    if not created:
        raise HTTPException(status_code=409, detail=f"Tài khoản {key} đã tồn tại")
    return {"message": f"Đã tạo tài khoản {pname} ({acc_num})", "selected_id": key, "data": created}


@app.post("/admin/api/accounts/{composite_key}/transactions")
async def admin_create_transaction(composite_key: str, payload: BankTxCreate):
    key = composite_key.strip().upper()
    tx_id = f"TX-{key.split(':')[0]}-{datetime.now().strftime('%m%d%H%M')}-{secrets.token_hex(2).upper()}"

    def _mutate(data: dict):
        acc = (data.get("accounts") or {}).get(key)
        if not acc:
            return "NOT_FOUND"
        bal = int(acc.get("balance") or 0)
        if payload.type == "EXPENSE" and bal < payload.amount:
            return "INSUFFICIENT"
        acc["balance"] = bal + payload.amount if payload.type == "INCOME" else bal - payload.amount
        txs = acc.setdefault("transactions", [])
        txs.insert(
            0,
            {
                "tx_id": tx_id,
                "type": payload.type,
                "amount": payload.amount,
                "content": payload.content.strip(),
                "occurred_at": _vn_now_iso(),
            },
        )
        return tx_id

    res = await store.mutate(_mutate)
    if res == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    if res == "INSUFFICIENT":
        raise HTTPException(status_code=400, detail="Số dư tài khoản không đủ để ghi nhận khoản chi này")
    return {"message": "Đã ghi nhận giao dịch mới và cập nhật số dư", "selected_id": key, "tx_id": res}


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
