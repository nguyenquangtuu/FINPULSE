"""Backward-compatible facade delegating all integration protocols to the modular `adapters` package."""

from app.integrations.adapters import (
    AdapterRegistry,
    BaseProviderAdapter as BaseAppDriver,
    ComingSoonStubAdapter,
    EWalletTokenAdapter,
    EvnHmacAdapter,
    FptOAuth2Adapter,
    OpenBankTokenAdapter,
    SawacoXmlAdapter,
    TdtuTuitionAdapter,
    get_adapter as get_driver,
    get_adapter_for_app,
    list_registered_adapters as list_registered_drivers,
)

__all__ = [
    "AdapterRegistry",
    "BaseAppDriver",
    "ComingSoonStubAdapter",
    "EWalletTokenAdapter",
    "EvnHmacAdapter",
    "FptOAuth2Adapter",
    "OpenBankTokenAdapter",
    "SawacoXmlAdapter",
    "TdtuTuitionAdapter",
    "get_adapter_for_app",
    "get_driver",
    "list_registered_drivers",
]
