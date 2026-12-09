from __future__ import annotations

from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import HTMLResponse

from shared.json_store import AtomicJsonStore
from shared.lookup_ui import render_lookup_page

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


@app.get("/", response_class=HTMLResponse)
async def lookup_ui():
    db = await store.read()
    samples = [
        (code, info.get("ho_ten", code))
        for code, info in (db.get("danh_bo_records") or {}).items()
    ]
    return render_lookup_page(
        provider_name="Cấp nước Đô thị SAWACO (Mock Provider :9102)",
        subtitle="Tra cứu danh bộ cấp nước & hóa đơn tiền nước (hỗ trợ chuẩn XML Legacy và JSON)",
        protocol_badge="Giao thức 2: X-Water-Api-Key + XML",
        accent_color="#0891B2",
        input_label="Số Danh bộ Nước (11 chữ số)",
        input_placeholder="VD: 13092837461",
        sample_items=samples,
        lookup_url_template="/public/lookup/{code}",
        protocol_hint="Header: X-Water-Api-Key: sawaco_static_token_2026 | Mặc định trả XML (<WaterLookupResponse>) hoặc truyền ?format=json",
    )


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
