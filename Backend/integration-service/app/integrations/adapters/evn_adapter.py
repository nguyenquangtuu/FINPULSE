from __future__ import annotations

import hashlib
import hmac
import time
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.core.errors import AppError
from app.integrations.adapters.base import (
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)


@register_adapter("EVN_DRIVER")
class EvnHmacAdapter(BaseProviderAdapter):
    """Concrete Adapter for EVN Electricity Provider using HMAC-SHA256 Request Signing (:9101)."""

    driver_key = "EVN_HMAC_ADAPTER"
    display_name = "Điện lực EVN — Giao thức ký số HMAC-SHA256 (:9101)"
    protocol_label = "HMAC-SHA256 Signature"
    is_implemented = True
    sample_hints = [
        {"code": "PE010029384", "label": "Nguyễn Minh Quân (Q.7 — 1 chưa đóng, 1 đã đóng)"},
        {"code": "PE010088888", "label": "Trần Thu Hà (Phòng trọ — Đã thanh toán)"},
    ]

    def _build_hmac_headers(self, path: str, app_secrets: Dict[str, str]) -> Dict[str, str]:
        agency = app_secrets.get("agency_code") or "EVN_FINPULSE"
        secret = app_secrets.get("api_secret") or "evn_hmac_secret_2026"
        ts = str(int(time.time()))
        sig = hmac.new(
            secret.encode("utf-8"),
            f"{agency}|{ts}|{path}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "X-EVN-Agency": agency,
            "X-EVN-Timestamp": ts,
            "X-EVN-Signature": sig,
        }

    def _resolve_base_url(self, app_record: Dict[str, Any]) -> str:
        pub = app_record.get("public_config") or {}
        return (pub.get("base_url") or "http://mock-providers:9101").rstrip("/")

    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        code = self.normalize_raw_identifier(raw_identifier, app_record).upper()
        base_url = self._resolve_base_url(app_record)
        path = f"/api/v1/customers/{code}"
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}{path}",
            provider_label="Điện lực EVN",
            headers=self._build_hmac_headers(path, app_secrets),
        )
        if resp.status_code == 404:
            raise AppError(
                "EVN_CUSTOMER_NOT_FOUND",
                f"Không tìm thấy Mã khách hàng Điện lực '{code}' trên hệ thống EVN. Hãy thử mã mẫu PE010029384.",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise AppError(
                "EVN_AUTH_FAILED",
                f"Xác thực chữ ký HMAC với cổng Điện lực EVN thất bại (HTTP {resp.status_code})",
                status_code=502,
            )
        data = resp.json()
        holder = data.get("customer_name") or ""
        addr = data.get("address") or ""
        return VerifiedLinkProfile(
            normalized_identifier=code,
            holder_name=holder,
            detail_text=addr,
            extra_metadata={
                "customer_name": holder,
                "address_note": (metadata or {}).get("address_note") or addr,
                "power_company": data.get("power_company") or "EVN",
                "meter_serial": data.get("meter_serial") or "",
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
        code = connection["account_identifier"].strip().upper()
        base_url = self._resolve_base_url(app_record)
        path = f"/api/v1/customers/{code}/bills"
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}{path}",
            provider_label="Điện lực EVN",
            headers=self._build_hmac_headers(path, app_secrets),
        )
        if resp.status_code == 404:
            raise AppError("EVN_CUSTOMER_NOT_FOUND", f"Mã khách hàng EVN '{code}' không còn tồn tại", status_code=404)
        if resp.status_code >= 400:
            raise AppError("EVN_SYNC_FAILED", f"Không thể đồng bộ hóa đơn điện EVN (HTTP {resp.status_code})", status_code=502)

        payload = resp.json()
        cust_name = payload.get("customer_name") or code
        items: List[CanonicalSyncItem] = []
        for b in payload.get("bills") or []:
            period = str(b.get("period") or "")
            status = "PAID" if str(b.get("payment_status") or "").upper() == "PAID" else "UNPAID"
            items.append(
                CanonicalSyncItem(
                    external_item_id=str(b.get("bill_id") or f"EVN-{code}-{period}"),
                    item_kind="BILL",
                    tx_type="EXPENSE",
                    title=f"Tiền điện EVN kỳ {period} ({b.get('kwh_used', 0)} kWh) — {cust_name}",
                    period_label=period,
                    amount=Decimal(str(b.get("amount") or 0)),
                    item_status=status,
                    occurred_or_due_at=b.get("paid_at") or b.get("due_date"),
                    raw_payload=b,
                )
            )
        return items
