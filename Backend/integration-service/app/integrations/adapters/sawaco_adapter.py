from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET

from app.core.errors import AppError
from app.integrations.adapters.base import (
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)


@register_adapter("SAWACO_DRIVER")
class SawacoXmlAdapter(BaseProviderAdapter):
    """Concrete Adapter for SAWACO Water Provider using Static API-Key + Legacy XML Parsing (:9102)."""

    driver_key = "SAWACO_XML_ADAPTER"
    display_name = "Cấp nước SAWACO — Giao thức X-Water-Api-Key & XML (:9102)"
    protocol_label = "API-Key + XML Payload"
    is_implemented = True
    sample_hints = [
        {"code": "13092837461", "label": "Nguyễn Minh Quân (Nhà Bè — 1 chưa thu, 1 đã thu)"},
        {"code": "13099998888", "label": "Lê Hoàng Nam (Tân Hòa — Đã thu)"},
    ]

    def _resolve_base_url(self, app_record: Dict[str, Any]) -> str:
        pub = app_record.get("public_config") or {}
        return (pub.get("base_url") or "http://mock-providers:9102").rstrip("/")

    def _resolve_token(self, app_secrets: Dict[str, str]) -> str:
        return app_secrets.get("api_token") or "sawaco_static_token_2026"

    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        danh_bo = self.normalize_raw_identifier(raw_identifier, app_record)
        base_url = self._resolve_base_url(app_record)
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}/api/v1/danh-bo/{danh_bo}",
            provider_label="Cấp nước SAWACO",
            headers={"X-Water-Api-Key": self._resolve_token(app_secrets)},
        )
        if resp.status_code == 404:
            raise AppError(
                "SAWACO_DANHBO_NOT_FOUND",
                f"Không tìm thấy Danh bộ nước '{danh_bo}' trên cổng SAWACO. Hãy thử mã mẫu 13092837461.",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise AppError(
                "SAWACO_AUTH_FAILED",
                f"Xác thực khóa X-Water-Api-Key với cổng SAWACO thất bại (HTTP {resp.status_code})",
                status_code=502,
            )
        root = ET.fromstring(resp.text)
        ho_ten = root.findtext("HoTen") or ""
        dia_chi = root.findtext("DiaChi") or ""
        don_vi = root.findtext("DonViCapNuoc") or "SAWACO"
        return VerifiedLinkProfile(
            normalized_identifier=danh_bo,
            holder_name=ho_ten,
            detail_text=dia_chi,
            extra_metadata={
                "customer_name": ho_ten,
                "address_note": (metadata or {}).get("address_note") or dia_chi,
                "water_company": don_vi,
                "protocol": self.protocol_label,
            },
        )

    async def pull_sync_data(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
        connection_credentials: Dict[str, str],
    ) -> List[CanonicalSyncItem]:
        danh_bo = connection["account_identifier"].strip()
        base_url = self._resolve_base_url(app_record)
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}/api/v1/danh-bo/{danh_bo}/hoa-don",
            provider_label="Cấp nước SAWACO",
            headers={"X-Water-Api-Key": self._resolve_token(app_secrets)},
        )
        if resp.status_code == 404:
            raise AppError("SAWACO_DANHBO_NOT_FOUND", f"Danh bộ nước '{danh_bo}' không tồn tại", status_code=404)
        if resp.status_code >= 400:
            raise AppError("SAWACO_SYNC_FAILED", f"Không thể lấy hóa đơn nước SAWACO (HTTP {resp.status_code})", status_code=502)

        root = ET.fromstring(resp.text)
        ho_ten = root.findtext("HoTen") or danh_bo
        items: List[CanonicalSyncItem] = []
        for hd in root.findall("./DanhSachHoaDon/HoaDon"):
            ky = hd.findtext("Ky") or ""
            m3 = hd.findtext("TieuThuM3") or "0"
            st_raw = (hd.findtext("TinhTrang") or "").strip().upper()
            status = "PAID" if st_raw in ("DA_THU", "PAID") else "UNPAID"
            ma_hd = hd.findtext("MaHD") or f"SW-{danh_bo}-{ky}"
            items.append(
                CanonicalSyncItem(
                    external_item_id=ma_hd,
                    item_kind="BILL",
                    tx_type="EXPENSE",
                    title=f"Tiền nước SAWACO kỳ {ky} ({m3} m³) — {ho_ten}",
                    period_label=ky,
                    amount=Decimal(str(hd.findtext("TongTien") or 0)),
                    item_status=status,
                    occurred_or_due_at=hd.findtext("NgayThu") or hd.findtext("HanThanhToan"),
                    raw_payload={
                        "ma_hd": ma_hd,
                        "ky": ky,
                        "tieu_thu_m3": int(m3) if m3.isdigit() else 0,
                        "tinh_trang": st_raw,
                        "ho_ten": ho_ten,
                    },
                )
            )
        return items
