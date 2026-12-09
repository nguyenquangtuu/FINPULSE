from abc import ABC
from typing import Any, Dict, Type
from app.core.errors import AppError
from app.core.masking import normalize_identifier


class BaseAppDriver(ABC):
    """Extensible Plug-and-Play Driver contract for Integration Apps.

    Phase 1 implements link input normalization & metadata preparation.
    Phase 2 will plug concrete sync_transactions() and check_utility_bills() implementations per driver.
    """

    driver_key: str = "GENERIC_DRIVER"
    display_name: str = "Generic Integration Driver"

    async def validate_and_prepare_link(
        self,
        app_record: Dict[str, Any],
        provider_code: str | None,
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> Dict[str, Any]:
        normalized = normalize_identifier(raw_identifier, app_record.get("identifier_mask_mode", "LAST4"))
        if len(normalized) < 3:
            raise AppError(
                "INVALID_ACCOUNT_IDENTIFIER",
                "Số tài khoản hoặc mã định danh liên kết phải có ít nhất 3 ký tự hợp lệ",
                status_code=400,
            )
        return {
            "normalized_identifier": normalized,
            "metadata": metadata or {},
        }

    async def sync_transactions(self, connection: Dict[str, Any], app_secrets: Dict[str, str]) -> Dict[str, Any]:
        return {"status": "stub", "message": f"Driver {self.driver_key} sync engine reserved for Phase 2"}


class SepayDriver(BaseAppDriver):
    driver_key = "SEPAY_DRIVER"
    display_name = "SePay Bank Hub (OAuth2 & Webhook IPN)"


class OpenBankingDriver(BaseAppDriver):
    driver_key = "OPENBANKING_DRIVER"
    display_name = "NAPAS Open Banking Direct"


class WebhookBridgeDriver(BaseAppDriver):
    driver_key = "WEBHOOK_DRIVER"
    display_name = "Inbound Webhook / API Key Bridge"


class EWalletDriver(BaseAppDriver):
    driver_key = "EWALLET_DRIVER"
    display_name = "E-Wallet Account Link"


class UtilityBillerDriver(BaseAppDriver):
    driver_key = "BILLER_DRIVER"
    display_name = "Utility & Telecom Bill Checker"


DRIVER_REGISTRY: Dict[str, BaseAppDriver] = {
    cls.driver_key: cls()
    for cls in (
        BaseAppDriver,
        SepayDriver,
        OpenBankingDriver,
        WebhookBridgeDriver,
        EWalletDriver,
        UtilityBillerDriver,
    )
}


def get_driver(driver_key: str) -> BaseAppDriver:
    return DRIVER_REGISTRY.get((driver_key or "").upper(), DRIVER_REGISTRY["GENERIC_DRIVER"])


def list_registered_drivers() -> list[dict]:
    return [{"driver_key": k, "display_name": drv.display_name} for k, drv in DRIVER_REGISTRY.items()]
