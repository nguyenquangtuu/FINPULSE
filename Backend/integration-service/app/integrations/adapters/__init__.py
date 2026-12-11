from app.integrations.adapters.base import (
    AdapterRegistry,
    BaseProviderAdapter,
    CanonicalSyncItem,
    VerifiedLinkProfile,
    register_adapter,
)
from app.integrations.adapters.coming_soon_adapter import ComingSoonStubAdapter
from app.integrations.adapters.evn_adapter import EvnHmacAdapter
from app.integrations.adapters.fpt_adapter import FptOAuth2Adapter
from app.integrations.adapters.openbank_adapter import EWalletTokenAdapter, OpenBankTokenAdapter
from app.integrations.adapters.sawaco_adapter import SawacoXmlAdapter
from app.integrations.adapters.tdtu_adapter import TdtuTuitionAdapter


def get_adapter(driver_key: str) -> BaseProviderAdapter:
    return AdapterRegistry.get(driver_key)


def get_adapter_for_app(app_record: dict) -> BaseProviderAdapter:
    return AdapterRegistry.resolve_for_app(app_record)


def list_registered_adapters() -> list[dict]:
    return AdapterRegistry.list_registered()


__all__ = [
    "AdapterRegistry",
    "BaseProviderAdapter",
    "CanonicalSyncItem",
    "ComingSoonStubAdapter",
    "EWalletTokenAdapter",
    "EvnHmacAdapter",
    "FptOAuth2Adapter",
    "OpenBankTokenAdapter",
    "SawacoXmlAdapter",
    "TdtuTuitionAdapter",
    "VerifiedLinkProfile",
    "get_adapter",
    "get_adapter_for_app",
    "list_registered_adapters",
    "register_adapter",
]
