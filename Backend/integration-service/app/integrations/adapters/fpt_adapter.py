from __future__ import annotations

import time
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from app.core.errors import AppError
from app.integrations.adapters.base import (
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)


@register_adapter("FPT_DRIVER")
class FptOAuth2Adapter(BaseProviderAdapter):
    """Concrete Adapter for FPT Telecom / ISP Provider using OAuth2 Client Credentials (:9103)."""

    driver_key = "FPT_OAUTH_ADAPTER"
    display_name = "Viễn thông FPT / ISP — Giao thức OAuth2 Bearer Token (:9103)"
    protocol_label = "OAuth2 Client Credentials"
    is_implemented = True
    sample_hints = [
        {"code": "SGN829104", "label": "Nguyễn Minh Quân (FPT Sky 1Gbps — 295.000đ)"},
        {"code": "HN552019", "label": "Phạm Quốc Bảo (VNPT Home Mesh — Đã thanh toán)"},
    ]

    # Cache (base_url, client_id) -> (access_token, expiry_ts)
    _token_cache: Dict[Tuple[str, str], Tuple[str, float]] = {}

    def _resolve_base_url(self, app_record: Dict[str, Any]) -> str:
        pub = app_record.get("public_config") or {}
        return (pub.get("base_url") or "http://mock-providers:9103").rstrip("/")

    async def _obtain_access_token(
        self,
        http_client: Any,
        base_url: str,
        app_secrets: Dict[str, str],
        force_refresh: bool = False,
    ) -> str:
        cid = app_secrets.get("client_id") or "fpt_finpulse_client"
        csec = app_secrets.get("telecom_api_key") or app_secrets.get("client_secret") or "fpt_oauth_secret_2026"
        cache_key = (base_url, cid)
        now = time.time()
        if not force_refresh and cache_key in self._token_cache:
            tok, exp = self._token_cache[cache_key]
            if exp > now + 30:
                return tok

        resp = await self.safe_request(
            http_client,
            "POST",
            f"{base_url}/oauth/token",
            provider_label="Viễn thông FPT / ISP",
            json={"client_id": cid, "client_secret": csec},
        )
        if resp.status_code >= 400:
            raise AppError(
                "FPT_OAUTH_FAILED",
                f"Xác thực OAuth2 Client Credentials với cổng FPT Telecom thất bại (HTTP {resp.status_code})",
                status_code=502,
            )
        body = resp.json()
        access_token = body.get("access_token")
        if not access_token:
            raise AppError("FPT_OAUTH_FAILED", "Cổng FPT không cấp phát access_token hợp lệ", status_code=502)
        ttl = int(body.get("expires_in") or 3600)
        self._token_cache[cache_key] = (access_token, now + ttl)
        return access_token

    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        contract_code = self.normalize_raw_identifier(raw_identifier, app_record).upper()
        base_url = self._resolve_base_url(app_record)
        token = await self._obtain_access_token(http_client, base_url, app_secrets)
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}/api/v2/contracts/{contract_code}",
            provider_label="Viễn thông FPT / ISP",
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code == 401:
            token = await self._obtain_access_token(http_client, base_url, app_secrets, force_refresh=True)
            resp = await self.safe_request(
                http_client,
                "GET",
                f"{base_url}/api/v2/contracts/{contract_code}",
                provider_label="Viễn thông FPT / ISP",
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.status_code == 404:
            raise AppError(
                "FPT_CONTRACT_NOT_FOUND",
                f"Không tìm thấy Mã hợp đồng Internet '{contract_code}'. Hãy thử mã mẫu SGN829104 hoặc HN552019.",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise AppError(
                "FPT_VERIFY_FAILED",
                f"Không thể xác minh hợp đồng Internet (HTTP {resp.status_code})",
                status_code=502,
            )
        rec = resp.json()
        subscriber = rec.get("subscriber_name") or ""
        isp_name = rec.get("isp_name") or (metadata or {}).get("isp_name") or "FPT Telecom"
        plan_name = rec.get("plan_name") or ""
        return VerifiedLinkProfile(
            normalized_identifier=contract_code,
            holder_name=subscriber,
            detail_text=f"{isp_name} — {plan_name}".strip(" —"),
            extra_metadata={
                "subscriber_name": subscriber,
                "isp_name": isp_name,
                "plan_name": plan_name,
                "monthly_fee": rec.get("monthly_fee"),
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
        contract_code = connection["account_identifier"].strip().upper()
        base_url = self._resolve_base_url(app_record)
        token = await self._obtain_access_token(http_client, base_url, app_secrets)
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}/api/v2/contracts/{contract_code}/invoices",
            provider_label="Viễn thông FPT / ISP",
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code == 401:
            token = await self._obtain_access_token(http_client, base_url, app_secrets, force_refresh=True)
            resp = await self.safe_request(
                http_client,
                "GET",
                f"{base_url}/api/v2/contracts/{contract_code}/invoices",
                provider_label="Viễn thông FPT / ISP",
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.status_code == 404:
            raise AppError("FPT_CONTRACT_NOT_FOUND", f"Hợp đồng Internet '{contract_code}' không tồn tại", status_code=404)
        if resp.status_code >= 400:
            raise AppError("FPT_SYNC_FAILED", f"Không thể tải hóa đơn cước Internet (HTTP {resp.status_code})", status_code=502)

        data = resp.json()
        subscriber = data.get("subscriber_name") or contract_code
        items: List[CanonicalSyncItem] = []
        for inv in data.get("invoices") or []:
            bmonth = str(inv.get("billing_month") or "")
            status = "PAID" if str(inv.get("status") or "").upper() in ("PAID", "SETTLED") else "UNPAID"
            items.append(
                CanonicalSyncItem(
                    external_item_id=str(inv.get("invoice_no") or f"ISP-{contract_code}-{bmonth}"),
                    item_kind="BILL",
                    tx_type="EXPENSE",
                    title=f"Cước Internet {contract_code} kỳ {bmonth} — {subscriber}",
                    period_label=bmonth,
                    amount=Decimal(str(inv.get("amount") or 0)),
                    item_status=status,
                    occurred_or_due_at=inv.get("settled_at") or inv.get("due_date"),
                    raw_payload=inv,
                )
            )
        return items
