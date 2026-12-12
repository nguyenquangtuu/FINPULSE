from __future__ import annotations

from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from shared.admin_ui import render_admin_portal
from shared.json_store import AtomicJsonStore

DATA_FILE = Path(__file__).resolve().parent / "tdtu_data.json"


def _default_seed() -> dict:
    return {
        "valid_partners": {"FINPULSE_PARTNER": "tdtu_tuition_partner_secret_2026"},
        "students": {},
    }


store = AtomicJsonStore(DATA_FILE, _default_seed)

app = FastAPI(
    title="Mock TDTU Tuition Provider API (:9105)",
    version="1.0.0",
    description="Cổng dịch vụ ảo Học phí Đại học Tôn Đức Thắng — JSON Store + Partner API",
)


def _vn_today_iso() -> str:
    return datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")


def _fmt_date(raw: Optional[str]) -> str:
    s = str(raw or "")
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        y, m, d = s[:10].split("-")
        return f"{d}/{m}/{y}"
    return s


def _fmt_vnd(n: float) -> str:
    return f"{int(round(float(n or 0))):,}".replace(",", ".") + " ₫"


async def verify_partner(
    x_partner_id: Optional[str] = Header(None),
    x_partner_secret: Optional[str] = Header(None),
):
    if not x_partner_id or not x_partner_secret:
        raise HTTPException(status_code=401, detail="Missing X-Partner-Id or X-Partner-Secret header")
    db = await store.read()
    partners = db.get("valid_partners") or {}
    expected = partners.get(x_partner_id.strip())
    if not expected or expected != x_partner_secret.strip():
        raise HTTPException(status_code=403, detail="Invalid partner credentials")
    return x_partner_id.strip()


@app.get("/health")
async def health():
    return {"status": "ok", "provider": "tdtu_tuition", "protocol": "X-Partner-Id + X-Partner-Secret"}


class StudentCreate(BaseModel):
    mssv: str = Field(..., min_length=4, max_length=20)
    student_name: str = Field(..., min_length=2, max_length=120)
    major: str = Field("Khoa học Máy tính", max_length=120)
    faculty: str = Field("Khoa Công nghệ Thông tin", max_length=160)


class TuitionBillCreate(BaseModel):
    semester: str = Field(..., min_length=3, max_length=40)
    credits: int = Field(15, ge=1, le=40)
    amount: int = Field(..., gt=0)
    due_date: str = Field(..., min_length=8, max_length=20)
    status: str = Field("UNPAID", pattern="^(PAID|UNPAID)$")


class TuitionStatusPatch(BaseModel):
    status: str = Field(..., pattern="^(PAID|UNPAID)$")


@app.get("/", response_class=HTMLResponse)
async def admin_portal():
    return render_admin_portal(
        portal_key="tdtu",
        brand_name="TDTU Tuition",
        brand_sub="Học phí ĐH · :9105",
        brand_short="TD",
        accent_color="#004C99",
        mode="BILLING",
        entity_label="sinh viên",
        item_label="học phí",
        add_entity_title="Thêm sinh viên",
        add_entity_endpoint="/admin/api/students",
        add_entity_fields=[
            {"name": "mssv", "label": "Mã số sinh viên (MSSV)", "type": "text", "placeholder": "VD: 522H0099", "required": True},
            {"name": "student_name", "label": "Họ tên sinh viên", "type": "text", "placeholder": "VD: Phạm Minh Khôi", "required": True},
            {"name": "major", "label": "Ngành học", "type": "text", "default": "Khoa học Máy tính"},
            {"name": "faculty", "label": "Khoa", "type": "text", "default": "Khoa Công nghệ Thông tin"},
        ],
        add_item_title="Phát hành học phí",
        add_item_endpoint_tpl="/admin/api/students/{id}/bills",
        add_item_fields=[
            {"name": "semester", "label": "Học kỳ", "type": "text", "default": "HK2 2026-2027", "required": True},
            {"name": "credits", "label": "Số tín chỉ", "type": "number", "default": 16, "required": True},
            {"name": "amount", "label": "Số tiền học phí (VNĐ)", "type": "number", "default": 13500000, "required": True},
            {"name": "due_date", "label": "Hạn đóng học phí", "type": "date", "default": "2027-05-20", "required": True},
            {
                "name": "status",
                "label": "Trạng thái ban đầu",
                "type": "select",
                "default": "UNPAID",
                "options": [
                    {"value": "UNPAID", "label": "Chưa đóng (UNPAID)"},
                    {"value": "PAID", "label": "Đã đóng (PAID)"},
                ],
            },
        ],
        toggle_item_endpoint_tpl="/admin/api/students/{id}/bills/{item_id}",
        lookup_url_tpl="/public/lookup/{code}",
        protocol_name="Partner API (X-Partner-Id + X-Partner-Secret)",
        protocol_steps=[
            "FINPULSE gửi cặp header X-Partner-Id và X-Partner-Secret.",
            "Gọi GET /api/tuitions/partner/students/{mssv}/bills để lấy thông tin sinh viên và công nợ học phí.",
            "Dữ liệu lưu trực tiếp trong file JSON tdtu_data.json, không cần MySQL riêng.",
        ],
        raw_format="JSON",
    )


@app.get("/admin/api/overview")
async def admin_overview():
    db = await store.read()
    students = db.get("students") or {}
    entities = []
    total_bills = 0
    unpaid_count = 0
    unpaid_total = 0

    for mssv, st in students.items():
        bills = st.get("bills") or []
        s_unpaid = [b for b in bills if str(b.get("status", "")).upper() != "PAID"]
        total_bills += len(bills)
        unpaid_count += len(s_unpaid)
        unpaid_total += sum(int(b.get("amount") or 0) for b in s_unpaid)

        items = []
        for b in bills:
            is_paid = str(b.get("status", "")).upper() == "PAID"
            extra_date = (
                f"Đã đóng: {_fmt_date(b.get('paid_at'))}"
                if is_paid and b.get("paid_at")
                else f"Hạn đóng: {_fmt_date(b.get('due_date'))}"
            )
            credits_txt = f" ({b.get('credits')} TC)" if b.get("credits") else ""
            items.append(
                {
                    "id": b.get("tuition_id") or b.get("semester"),
                    "title": f"Học phí {b.get('semester')}{credits_txt}",
                    "period": b.get("semester"),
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
                "id": mssv,
                "code": mssv,
                "title": st.get("student_name") or mssv,
                "subtitle": f"{st.get('major') or ''} · {st.get('faculty') or ''}".strip(" ·"),
                "badge": f"{len(s_unpaid)} kỳ chưa đóng" if s_unpaid else "Đã đóng đủ",
                "badge_tone": "warning" if s_unpaid else "positive",
                "meta": [
                    {"label": "MSSV", "value": mssv, "mono": True},
                    {"label": "Ngành", "value": st.get("major") or "—"},
                    {"label": "Khoa", "value": st.get("faculty") or "—"},
                ],
                "items": items,
            }
        )

    creds = []
    for pid, sec in (db.get("valid_partners") or {}).items():
        creds.append({"label": "X-Partner-Id", "value": pid, "is_secret": False})
        creds.append({"label": "X-Partner-Secret", "value": sec, "is_secret": True})

    return {
        "kpis": [
            {"label": "Sinh viên", "value": str(len(entities)), "sub": "Hồ sơ học phí", "tone": ""},
            {"label": "Tổng kỳ học phí", "value": str(total_bills), "sub": "Tất cả học kỳ", "tone": ""},
            {"label": "Chưa đóng", "value": str(unpaid_count), "sub": "Kỳ công nợ", "tone": "warning" if unpaid_count else "positive"},
            {"label": "Tổng công nợ", "value": _fmt_vnd(unpaid_total), "sub": "Cần thanh toán", "tone": "accent"},
        ],
        "entities": entities,
        "credentials": creds,
    }


@app.post("/admin/api/students")
async def admin_create_student(payload: StudentCreate):
    mssv = payload.mssv.strip().upper()

    def _mutate(data: dict):
        students = data.setdefault("students", {})
        if mssv in students:
            return None
        students[mssv] = {
            "mssv": mssv,
            "student_name": payload.student_name.strip(),
            "major": payload.major.strip() or "Khoa học Máy tính",
            "faculty": payload.faculty.strip() or "Khoa Công nghệ Thông tin",
            "bills": [],
        }
        return students[mssv]

    created = await store.mutate(_mutate)
    if not created:
        raise HTTPException(status_code=409, detail=f"MSSV {mssv} đã tồn tại")
    return {"message": f"Đã thêm sinh viên {mssv}", "selected_id": mssv, "data": created}


@app.post("/admin/api/students/{mssv}/bills")
async def admin_create_bill(mssv: str, payload: TuitionBillCreate):
    code = mssv.strip().upper()
    tid = payload.semester.strip().upper().replace(" ", "-")

    def _mutate(data: dict):
        st = (data.get("students") or {}).get(code)
        if not st:
            return "NOT_FOUND"
        bills = st.setdefault("bills", [])
        if any(b.get("tuition_id") == tid for b in bills):
            return "DUP"
        is_paid = payload.status == "PAID"
        bills.insert(
            0,
            {
                "tuition_id": tid,
                "semester": payload.semester.strip(),
                "credits": payload.credits,
                "amount": payload.amount,
                "due_date": payload.due_date.strip(),
                "status": payload.status,
                "paid_at": _vn_today_iso() if is_paid else "",
            },
        )
        return tid

    res = await store.mutate(_mutate)
    if res == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên")
    if res == "DUP":
        raise HTTPException(status_code=409, detail=f"Học phí kỳ {payload.semester} đã tồn tại")
    return {"message": f"Đã phát hành học phí {payload.semester}", "selected_id": code}


@app.patch("/admin/api/students/{mssv}/bills/{tuition_id}")
async def admin_patch_bill(mssv: str, tuition_id: str, payload: TuitionStatusPatch):
    code = mssv.strip().upper()

    def _mutate(data: dict):
        st = (data.get("students") or {}).get(code)
        if not st:
            return None
        for b in st.get("bills") or []:
            if b.get("tuition_id") == tuition_id:
                b["status"] = payload.status
                b["paid_at"] = _vn_today_iso() if payload.status == "PAID" else ""
                return b
        return None

    updated = await store.mutate(_mutate)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy khoản học phí")
    return {"updated": updated}


@app.get("/public/lookup/{mssv}")
async def public_lookup(mssv: str):
    db = await store.read()
    st = (db.get("students") or {}).get(mssv.strip().upper())
    if not st:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy MSSV {mssv}")
    return {"data": st}


# --- PROTECTED PARTNER INTEGRATION ENDPOINT FOR FINPULSE ---
@app.get("/api/tuitions/partner/students/{mssv}/bills", dependencies=[Depends(verify_partner)])
async def partner_get_student_bills(mssv: str):
    db = await store.read()
    st = (db.get("students") or {}).get(mssv.strip().upper())
    if not st:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy MSSV {mssv}")
    return {"data": st}
