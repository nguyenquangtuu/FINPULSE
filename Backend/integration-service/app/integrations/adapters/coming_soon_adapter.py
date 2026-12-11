from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.errors import AppError
from app.integrations.adapters.base import (
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)


@register_adapter("GENERIC_DRIVER", "WEBHOOK_DRIVER", "SEPAY_DRIVER")
class ComingSoonStubAdapter(BaseProviderAdapter):
    """Null-Object / Readiness State Adapter for apps still under development or awaiting live partner onboarding."""

    driver_key = "COMING_SOON_ADAPTER"
    display_name = "Đang cập nhật (Coming Soon Stub Adapter)"
    protocol_label = "Đang phát triển cổng kết nối"
    is_implemented = False
    sample_hints = []

    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        app_name = app_record.get("name") or app_record.get("app_id") or "Ứng dụng này"
        raise AppError(
            "APP_COMING_SOON",
            f"Cổng kết nối tự động cho '{app_name}' hiện đang được cập nhật và sẽ sớm ra mắt!",
            status_code=501,
        )

    async def pull_sync_data(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
        connection_credentials: Dict[str, str],
    ) -> List[CanonicalSyncItem]:
        app_name = app_record.get("name") or connection.get("app_id") or "Ứng dụng này"
        raise AppError(
            "APP_COMING_SOON",
            f"Tính năng đồng bộ dữ liệu tự động cho '{app_name}' đang được cập nhật.",
            status_code=501,
        )
