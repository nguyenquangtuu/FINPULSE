from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.core.errors import AppError
from app.integrations.adapters.base import (
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)


@register_adapter("TDTU_TUITION_DRIVER")
class TdtuTuitionAdapter(BaseProviderAdapter):
    """Concrete Adapter for TDTU iBanking Tuition SOA System (:8877) using X-Partner-Id & X-Partner-Secret."""

    driver_key = "TDTU_TUITION_ADAPTER"
    display_name = "Học phí Đại học TDTU — Partner API (:9105)"
    protocol_label = "X-Partner-Id + X-Partner-Secret"
    is_implemented = True
    sample_hints = [
        {"code": "521H0001", "label": "MSSV 521H0001 — Sinh viên CNTT (Tra cứu học phí)"},
        {"code": "521H0003", "label": "MSSV 521H0003 — Sinh viên KTPM"},
        {"code": "522H0017", "label": "MSSV 522H0017 — Sinh viên QTKD"},
    ]

    def _resolve_base_url(self, app_record: Dict[str, Any]) -> str:
        pub = app_record.get("public_config") or {}
        url = (pub.get("base_url") or "").strip()
        if not url or "host.docker.internal:8877" in url:
            return "http://mock-providers:9105"
        return url.rstrip("/")

    def _build_partner_headers(self, app_secrets: Dict[str, str]) -> Dict[str, str]:
        return {
            "X-Partner-Id": app_secrets.get("partner_id") or "FINPULSE_PARTNER",
            "X-Partner-Secret": app_secrets.get("partner_secret") or "tdtu_tuition_partner_secret_2026",
        }

    async def _query_student_bills(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        mssv: str,
        app_secrets: Dict[str, str],
    ) -> Dict[str, Any]:
        base_url = self._resolve_base_url(app_record)
        resp = await self.safe_request(
            http_client,
            "GET",
            f"{base_url}/api/tuitions/partner/students/{mssv}/bills",
            provider_label="Học phí Đại học TDTU (:9105)",
            headers=self._build_partner_headers(app_secrets),
        )
        if resp.status_code == 404:
            raise AppError(
                "TDTU_STUDENT_NOT_FOUND",
                f"Không tìm thấy Mã số sinh viên '{mssv}' trên hệ thống Học phí TDTU. Hãy kiểm tra lại MSSV.",
                status_code=404,
            )
        if resp.status_code >= 400:
            raise AppError(
                "TDTU_PROVIDER_ERROR",
                f"Lỗi truy vấn cổng Học phí TDTU (HTTP {resp.status_code})",
                status_code=502,
            )
        return resp.json().get("data") or {}

    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        mssv = self.normalize_raw_identifier(raw_identifier, app_record).upper()
        data = await self._query_student_bills(http_client, app_record, mssv, app_secrets)
        student_name = data.get("student_name") or (metadata or {}).get("student_note") or mssv
        major = data.get("major") or data.get("faculty") or "Đại học Tôn Đức Thắng"
        return VerifiedLinkProfile(
            normalized_identifier=mssv,
            holder_name=student_name,
            detail_text=major,
            extra_metadata={
                "student_name": student_name,
                "student_note": (metadata or {}).get("student_note") or f"{student_name} ({mssv})",
                "major": major,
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
        mssv = connection["account_identifier"].strip().upper()
        data = await self._query_student_bills(http_client, app_record, mssv, app_secrets)
        student_name = data.get("student_name") or mssv
        items: List[CanonicalSyncItem] = []
        for b in data.get("bills") or []:
            sem = str(b.get("semester") or "")
            tid = str(b.get("tuition_id") or sem)
            status = "PAID" if str(b.get("status") or "").upper() == "PAID" else "UNPAID"
            credits = b.get("credits")
            credits_suffix = f" ({credits} TC)" if credits else ""
            items.append(
                CanonicalSyncItem(
                    external_item_id=f"TDTU-{mssv}-{tid}",
                    item_kind="BILL",
                    tx_type="EXPENSE",
                    title=f"Học phí TDTU {sem}{credits_suffix} — {student_name} ({mssv})",
                    period_label=sem,
                    amount=Decimal(str(b.get("amount") or 0)),
                    item_status=status,
                    occurred_or_due_at=b.get("paid_at") or b.get("due_date") or sem,
                    raw_payload=b,
                )
            )
        return items
