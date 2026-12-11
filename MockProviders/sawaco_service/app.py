from __future__ import annotations

from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from shared.admin_ui import render_admin_portal
from shared.json_store import AtomicJsonStore

DATA_FILE = Path(__file__).resolve().parent / "sawaco_data.json"


def _default_seed() -> dict:
    return {"valid_api_tokens": ["sawaco_static_token_2026"], "danh_bo_records": {}}


store = AtomicJsonStore(DATA_FILE, _default_seed)

app = FastAPI(
    title="Mock SAWACO Water Provider API (:9102)",
    version="1.0.0",
    description="Cổng dịch vụ ảo Cấp nước SAWACO — Giao thức Legacy API-Key & XML/JSON Payload",
)


def _to_water_xml(rec: dict, include_bills: bool = True) -> str:
    bills_xml = ""
    if include_bills:
        items = []
        for b in rec.get("hoa_don") or []:
            items.append(
                f"""    <HoaDon>
      <MaHD>{escape(str(b.get('ma_hd', '')))}</MaHD>
      <Ky>{escape(str(b.get('ky', '')))}</Ky>
      <TieuThuM3>{int(b.get('tieu_thu_m3', 0))}</TieuThuM3>
      <TongTien>{int(b.get('tong_tien', 0))}</TongTien>
      <HanThanhToan>{escape(str(b.get('han_thanh_toan', '')))}</HanThanhToan>
      <TinhTrang>{escape(str(b.get('tinh_trang', '')))}</TinhTrang>
      <NgayThu>{escape(str(b.get('ngay_thu', '')))}</NgayThu>
    </HoaDon>"""
            )
        bills_xml = "\n  <DanhSachHoaDon>\n" + "\n".join(items) + "\n  </DanhSachHoaDon>"

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<WaterLookupResponse>
  <DanhBo>{escape(str(rec.get('danh_bo', '')))}</DanhBo>
  <HoTen>{escape(str(rec.get('ho_ten', '')))}</HoTen>
  <DiaChi>{escape(str(rec.get('dia_chi', '')))}</DiaChi>
  <DonViCapNuoc>{escape(str(rec.get('don_vi_cap_nuoc', '')))}</DonViCapNuoc>{bills_xml}
</WaterLookupResponse>"""


async def verify_water_token(x_water_api_key: Optional[str] = Header(None)):
    """Protocol 2: Legacy Static Token Header (`X-Water-Api-Key`)."""
    if not x_water_api_key:
        raise HTTPException(status_code=401, detail="Missing X-Water-Api-Key header")
    db = await store.read()
    if x_water_api_key.strip() not in (db.get("valid_api_tokens") or []):
        raise HTTPException(status_code=403, detail="Invalid X-Water-Api-Key")
    return True


@app.get("/health")
async def health():
    return {"status": "ok", "provider": "sawaco_water", "protocol": "API-Key + XML/JSON"}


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


class SawacoRecordCreate(BaseModel):
    danh_bo: str = Field(..., min_length=6, max_length=20)
    ho_ten: str = Field(..., min_length=2, max_length=120)
    dia_chi: str = Field("", max_length=255)
    don_vi_cap_nuoc: str = Field("Công ty CP Cấp nước Nhà Bè (SAWACO)", max_length=160)


class SawacoBillCreate(BaseModel):
    ky: str = Field(..., min_length=4, max_length=20)
    tieu_thu_m3: int = Field(..., ge=0)
    tong_tien: int = Field(..., gt=0)
    han_thanh_toan: str = Field(..., min_length=8, max_length=20)
    tinh_trang: str = Field("CHUA_THU", pattern="^(DA_THU|CHUA_THU)$")


class SawacoBillStatusPatch(BaseModel):
    status: str = Field(..., pattern="^(PAID|UNPAID|DA_THU|CHUA_THU)$")


@app.get("/", response_class=HTMLResponse)
async def admin_portal():
    return render_admin_portal(
        portal_key="sawaco",
        brand_name="SAWACO Billing",
        brand_sub="Cấp nước · :9102",
        brand_short="SW",
        accent_color="#0891B2",
        mode="BILLING",
        entity_label="danh bộ",
        item_label="hóa đơn nước",
        add_entity_title="Thêm danh bộ",
        add_entity_endpoint="/admin/api/records",
        add_entity_fields=[
            {"name": "danh_bo", "label": "Số danh bộ (11 chữ số)", "type": "text", "placeholder": "VD: 13098887777", "required": True},
            {"name": "ho_ten", "label": "Họ tên chủ hộ", "type": "text", "placeholder": "VD: Trần Quốc Huy", "required": True},
            {"name": "dia_chi", "label": "Địa chỉ cấp nước", "type": "text", "placeholder": "VD: 25 Lâm Văn Bền, Quận 7"},
            {"name": "don_vi_cap_nuoc", "label": "Đơn vị cấp nước", "type": "text", "default": "Công ty CP Cấp nước Nhà Bè (SAWACO)"},
        ],
        add_item_title="Phát hành hóa đơn nước",
        add_item_endpoint_tpl="/admin/api/records/{id}/bills",
        add_item_fields=[
            {"name": "ky", "label": "Kỳ hóa đơn (MM/YYYY)", "type": "text", "default": "01/2027", "required": True},
            {"name": "tieu_thu_m3", "label": "Lưu lượng tiêu thụ (m³)", "type": "number", "default": 17, "required": True},
            {"name": "tong_tien", "label": "Tổng tiền nước (VNĐ)", "type": "number", "default": 158000, "required": True},
            {"name": "han_thanh_toan", "label": "Hạn thanh toán", "type": "date", "default": "2027-01-20", "required": True},
            {
                "name": "tinh_trang",
                "label": "Trạng thái ban đầu",
                "type": "select",
                "default": "CHUA_THU",
                "options": [
                    {"value": "CHUA_THU", "label": "Chưa thanh toán (CHUA_THU)"},
                    {"value": "DA_THU", "label": "Đã thanh toán (DA_THU)"},
                ],
            },
        ],
        toggle_item_endpoint_tpl="/admin/api/records/{id}/bills/{item_id}",
        lookup_url_tpl="/public/lookup/{code}",
        protocol_name="Legacy API-Key Header + XML Payload",
        protocol_steps=[
            "FINPULSE gửi header X-Water-Api-Key để xác thực với cổng SAWACO.",
            "Gọi GET /api/v1/danh-bo/{danh_bo} và GET /api/v1/danh-bo/{danh_bo}/hoa-don.",
            "Phản hồi mặc định ở định dạng XML (<WaterLookupResponse>) với trạng thái DA_THU / CHUA_THU.",
        ],
        raw_format="XML",
    )


@app.get("/admin/api/overview")
async def admin_overview():
    db = await store.read()
    records = db.get("danh_bo_records") or {}
    entities = []
    total_bills = 0
    unpaid_count = 0
    unpaid_total = 0

    for code, r in records.items():
        bills = r.get("hoa_don") or []
        r_unpaid = [b for b in bills if str(b.get("tinh_trang", "")).upper() != "DA_THU"]
        total_bills += len(bills)
        unpaid_count += len(r_unpaid)
        unpaid_total += sum(int(b.get("tong_tien") or 0) for b in r_unpaid)

        items = []
        for b in bills:
            is_paid = str(b.get("tinh_trang", "")).upper() == "DA_THU"
            extra_date = f"Ngày thu: {_fmt_date(b.get('ngay_thu'))}" if is_paid and b.get("ngay_thu") else f"Hạn: {_fmt_date(b.get('han_thanh_toan'))}"
            items.append(
                {
                    "id": b.get("ma_hd") or f"SW-{code}-{b.get('ky')}",
                    "title": f"Tiền nước kỳ {b.get('ky')} ({b.get('tieu_thu_m3', 0)} m³)",
                    "period": b.get("ky"),
                    "extra": extra_date,
                    "amount": int(b.get("tong_tien") or 0),
                    "amount_sign": "",
                    "status": "PAID" if is_paid else "UNPAID",
                    "status_label": "Đã thanh toán" if is_paid else "Chưa thanh toán",
                    "date_text": _fmt_date(b.get("ngay_thu") or b.get("han_thanh_toan")),
                    "can_toggle": True,
                }
            )

        entities.append(
            {
                "id": code,
                "code": code,
                "title": r.get("ho_ten") or code,
                "subtitle": r.get("dia_chi") or r.get("don_vi_cap_nuoc") or "",
                "badge": f"{len(r_unpaid)} chưa thu" if r_unpaid else "Đã thu đủ",
                "badge_tone": "warning" if r_unpaid else "positive",
                "meta": [
                    {"label": "Số danh bộ", "value": code, "mono": True},
                    {"label": "Đơn vị cấp nước", "value": r.get("don_vi_cap_nuoc") or "SAWACO"},
                    {"label": "Địa chỉ", "value": r.get("dia_chi") or "—"},
                ],
                "items": items,
            }
        )

    creds = [
        {"label": f"X-Water-Api-Key #{idx + 1}", "value": tok, "is_secret": True}
        for idx, tok in enumerate(db.get("valid_api_tokens") or [])
    ]

    return {
        "kpis": [
            {"label": "Danh bộ cấp nước", "value": str(len(entities)), "sub": "Hộ đang hoạt động", "tone": ""},
            {"label": "Tổng số hóa đơn", "value": str(total_bills), "sub": "Tất cả các kỳ", "tone": ""},
            {"label": "Chưa thanh toán", "value": str(unpaid_count), "sub": "Hóa đơn CHUA_THU", "tone": "warning" if unpaid_count else "positive"},
            {"label": "Tổng tiền chờ thu", "value": _fmt_vnd(unpaid_total), "sub": "Cần gạch nợ", "tone": "accent"},
        ],
        "entities": entities,
        "credentials": creds,
    }


@app.post("/admin/api/records")
async def admin_create_record(payload: SawacoRecordCreate):
    code = payload.danh_bo.strip()

    def _mutate(data: dict):
        recs = data.setdefault("danh_bo_records", {})
        if code in recs:
            return None
        recs[code] = {
            "danh_bo": code,
            "ho_ten": payload.ho_ten.strip(),
            "dia_chi": payload.dia_chi.strip() or "TP.HCM",
            "don_vi_cap_nuoc": payload.don_vi_cap_nuoc.strip() or "SAWACO",
            "hoa_don": [],
        }
        return recs[code]

    created = await store.mutate(_mutate)
    if not created:
        raise HTTPException(status_code=409, detail=f"Số danh bộ {code} đã tồn tại")
    return {"message": f"Đã thêm danh bộ {code}", "selected_id": code, "data": created}


@app.post("/admin/api/records/{danh_bo}/bills")
async def admin_create_bill(danh_bo: str, payload: SawacoBillCreate):
    code = danh_bo.strip()
    ky_clean = payload.ky.strip().replace("/", "").replace("-", "")
    ma_hd = f"SW-{ky_clean}-{code}"

    def _mutate(data: dict):
        rec = (data.get("danh_bo_records") or {}).get(code)
        if not rec:
            return "NOT_FOUND"
        bills = rec.setdefault("hoa_don", [])
        if any(b.get("ma_hd") == ma_hd for b in bills):
            return "DUP"
        is_paid = payload.tinh_trang == "DA_THU"
        bills.insert(
            0,
            {
                "ma_hd": ma_hd,
                "ky": payload.ky.strip(),
                "tieu_thu_m3": payload.tieu_thu_m3,
                "tong_tien": payload.tong_tien,
                "han_thanh_toan": payload.han_thanh_toan.strip(),
                "tinh_trang": payload.tinh_trang,
                "ngay_thu": _vn_today_iso() if is_paid else "",
            },
        )
        return ma_hd

    res = await store.mutate(_mutate)
    if res == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="Không tìm thấy danh bộ")
    if res == "DUP":
        raise HTTPException(status_code=409, detail=f"Hóa đơn kỳ {payload.ky} đã tồn tại")
    return {"message": f"Đã phát hành hóa đơn nước kỳ {payload.ky}", "selected_id": code}


@app.patch("/admin/api/records/{danh_bo}/bills/{ma_hd}")
async def admin_patch_bill(danh_bo: str, ma_hd: str, payload: SawacoBillStatusPatch):
    code = danh_bo.strip()
    target = "DA_THU" if payload.status in ("PAID", "DA_THU") else "CHUA_THU"

    def _mutate(data: dict):
        rec = (data.get("danh_bo_records") or {}).get(code)
        if not rec:
            return None
        for b in rec.get("hoa_don") or []:
            if b.get("ma_hd") == ma_hd:
                b["tinh_trang"] = target
                b["ngay_thu"] = _vn_today_iso() if target == "DA_THU" else ""
                return b
        return None

    updated = await store.mutate(_mutate)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy hóa đơn nước")
    return {"updated": updated}


@app.get("/public/lookup/{danh_bo}")
async def public_ui_lookup(danh_bo: str):
    db = await store.read()
    rec = (db.get("danh_bo_records") or {}).get(danh_bo.strip())
    if not rec:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy danh bộ nước {danh_bo}")
    return Response(content=_to_water_xml(rec, include_bills=True), media_type="application/xml")


# --- PROTECTED PARTNER INTEGRATION ENDPOINTS FOR FINPULSE ---
@app.get("/api/v1/danh-bo/{danh_bo}", dependencies=[Depends(verify_water_token)])
async def verify_danh_bo_for_linking(
    danh_bo: str,
    format: str = Query("xml", pattern="^(xml|json)$"),
):
    db = await store.read()
    rec = (db.get("danh_bo_records") or {}).get(danh_bo.strip())
    if not rec:
        raise HTTPException(status_code=404, detail="Số danh bộ nước không tồn tại")
    if format == "json":
        return {
            "danh_bo": rec["danh_bo"],
            "ho_ten": rec["ho_ten"],
            "dia_chi": rec["dia_chi"],
            "don_vi_cap_nuoc": rec["don_vi_cap_nuoc"],
        }
    return Response(content=_to_water_xml(rec, include_bills=False), media_type="application/xml")


@app.get("/api/v1/danh-bo/{danh_bo}/hoa-don", dependencies=[Depends(verify_water_token)])
async def get_water_bills(
    danh_bo: str,
    format: str = Query("xml", pattern="^(xml|json)$"),
):
    db = await store.read()
    rec = (db.get("danh_bo_records") or {}).get(danh_bo.strip())
    if not rec:
        raise HTTPException(status_code=404, detail="Số danh bộ nước không tồn tại")
    if format == "json":
        return rec
    return Response(content=_to_water_xml(rec, include_bills=True), media_type="application/xml")
