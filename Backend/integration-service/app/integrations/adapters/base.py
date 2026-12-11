from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Type

from app.core.errors import AppError
from app.core.masking import normalize_identifier


@dataclass
class VerifiedLinkProfile:
    """Canonical result returned by an adapter when verifying an account/customer/student code on link."""

    normalized_identifier: str
    holder_name: Optional[str] = None
    detail_text: Optional[str] = None
    actual_balance: Optional[Decimal] = None
    credentials_to_encrypt: Dict[str, str] = field(default_factory=dict)
    extra_metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CanonicalSyncItem:
    """Canonical DTO representing a normalized external Bill or Transaction across all provider protocols."""

    external_item_id: str
    item_kind: str  # "BILL" | "TRANSACTION"
    title: str
    amount: Decimal
    item_status: str  # "PAID" | "UNPAID" | "COMPLETED"
    tx_type: str = "EXPENSE"  # "INCOME" | "EXPENSE"
    period_label: Optional[str] = None
    occurred_or_due_at: Optional[str] = None
    raw_payload: Dict[str, Any] = field(default_factory=dict)

    def to_record_dict(self) -> Dict[str, Any]:
        payload = dict(self.raw_payload or {})
        payload.setdefault("_canonical_tx_type", self.tx_type)
        return {
            "external_item_id": str(self.external_item_id)[:100],
            "item_kind": "TRANSACTION" if str(self.item_kind).upper() == "TRANSACTION" else "BILL",
            "title": str(self.title)[:255],
            "period_label": str(self.period_label)[:60] if self.period_label is not None else None,
            "amount": float(self.amount),
            "item_status": str(self.item_status).upper()[:30],
            "tx_type": "INCOME" if str(self.tx_type).upper() == "INCOME" else "EXPENSE",
            "occurred_or_due_at": str(self.occurred_or_due_at)[:40] if self.occurred_or_due_at else None,
            "raw_payload": payload,
        }


class BaseProviderAdapter(ABC):
    """Target Adapter Interface (Adapter + Null-Object Readiness State Pattern).

    Every external provider protocol implements this clean interface so `IntegrationService`
    never branches on `app_id` or provider-specific authentication schemes.
    """

    driver_key: str = "COMING_SOON_ADAPTER"
    display_name: str = "Base Provider Adapter"
    protocol_label: str = "Generic Protocol"
    is_implemented: bool = True
    sample_hints: List[Dict[str, Any]] = []

    def get_integration_status(self, app_record: Optional[Dict[str, Any]] = None) -> str:
        if not self.is_implemented:
            return "COMING_SOON"
        pub = (app_record or {}).get("public_config") or {}
        if str(pub.get("readiness_override") or "").upper() == "COMING_SOON":
            return "COMING_SOON"
        return "READY"

    def get_sample_hints(self, app_record: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        pub = (app_record or {}).get("public_config") or {}
        if isinstance(pub.get("sample_hints"), list) and pub["sample_hints"]:
            return list(pub["sample_hints"])
        return list(self.sample_hints)

    def normalize_raw_identifier(self, raw_identifier: str, app_record: Dict[str, Any]) -> str:
        normalized = normalize_identifier(raw_identifier, app_record.get("identifier_mask_mode", "LAST4"))
        if len(normalized) < 3:
            raise AppError(
                "INVALID_ACCOUNT_IDENTIFIER",
                "Số tài khoản hoặc mã định danh liên kết phải có ít nhất 3 ký tự hợp lệ",
                status_code=400,
            )
        return normalized

    async def safe_request(
        self,
        http_client: Any,
        method: str,
        url: str,
        provider_label: str,
        **kwargs: Any,
    ) -> Any:
        kwargs.setdefault("timeout", 8.0)
        try:
            req_fn = getattr(http_client, method.lower())
            return await req_fn(url, **kwargs)
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                "PROVIDER_OFFLINE",
                f"Hiện không kết nối được với {provider_label}. Dịch vụ của đối tác đang tạm gián đoạn, vui lòng thử lại sau ít phút.",
                status_code=503,
            ) from exc

    @abstractmethod
    async def verify_on_link(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
    ) -> VerifiedLinkProfile:
        """Verifies the target account/customer/student code against the external provider on link."""

    @abstractmethod
    async def pull_sync_data(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
        connection_credentials: Dict[str, str],
    ) -> List[CanonicalSyncItem]:
        """Pulls external bills or account transactions and normalizes them into CanonicalSyncItem records."""

    # --- Backward-compatible shim methods for legacy driver callers ---
    async def validate_and_prepare_link(
        self,
        app_record: Dict[str, Any],
        provider_code: Optional[str],
        raw_identifier: str,
        metadata: Dict[str, Any],
        app_secrets: Dict[str, str],
        http_client: Any = None,
    ) -> Dict[str, Any]:
        if http_client is None:
            normalized = self.normalize_raw_identifier(raw_identifier, app_record)
            return {"normalized_identifier": normalized, "metadata": metadata or {}}
        verified = await self.verify_on_link(
            http_client=http_client,
            app_record=app_record,
            provider_code=provider_code,
            raw_identifier=raw_identifier,
            metadata=metadata,
            app_secrets=app_secrets,
        )
        merged_meta = dict(metadata or {})
        merged_meta.update(verified.extra_metadata)
        return {
            "normalized_identifier": verified.normalized_identifier,
            "metadata": merged_meta,
            "verified_profile": verified,
        }

    async def fetch_external_items(
        self,
        http_client: Any,
        app_record: Dict[str, Any],
        connection: Dict[str, Any],
        app_secrets: Dict[str, str],
        connection_credentials: Optional[Dict[str, str]] = None,
    ) -> List[Dict[str, Any]]:
        items = await self.pull_sync_data(
            http_client=http_client,
            app_record=app_record,
            connection=connection,
            app_secrets=app_secrets,
            connection_credentials=connection_credentials or {},
        )
        return [it.to_record_dict() for it in items]


class AdapterRegistry:
    """Registry / Factory Pattern managing all concrete Provider Adapters & legacy driver_key aliases."""

    _adapters: Dict[str, BaseProviderAdapter] = {}
    _aliases: Dict[str, str] = {}

    @classmethod
    def register(cls, *aliases: str) -> Callable[[Type[BaseProviderAdapter]], Type[BaseProviderAdapter]]:
        def _decorator(adapter_cls: Type[BaseProviderAdapter]) -> Type[BaseProviderAdapter]:
            instance = adapter_cls()
            primary_key = instance.driver_key.strip().upper()
            cls._adapters[primary_key] = instance
            for alias in aliases:
                if alias and alias.strip():
                    cls._aliases[alias.strip().upper()] = primary_key
            return adapter_cls

        return _decorator

    @classmethod
    def resolve_for_app(cls, app_record: Dict[str, Any]) -> BaseProviderAdapter:
        raw_key = str(app_record.get("driver_key") or "").strip().upper()
        app_id = str(app_record.get("app_id") or "").strip().lower()
        pub = app_record.get("public_config") or {}
        biller_type = str(pub.get("biller_type") or "").strip().upper()

        # Smart disambiguation if DB still carries legacy shared `BILLER_DRIVER`
        if raw_key == "BILLER_DRIVER":
            if app_id == "evn_electric" or biller_type == "ELECTRICITY":
                raw_key = "EVN_HMAC_ADAPTER"
            elif app_id == "sawaco_water" or biller_type == "WATER":
                raw_key = "SAWACO_XML_ADAPTER"
            elif app_id == "fpt_internet" or biller_type == "INTERNET":
                raw_key = "FPT_OAUTH_ADAPTER"
            elif app_id == "tdtu_tuition" or biller_type == "TUITION":
                raw_key = "TDTU_TUITION_ADAPTER"

        return cls.get(raw_key)

    @classmethod
    def get(cls, driver_key: str) -> BaseProviderAdapter:
        norm = (driver_key or "").strip().upper()
        if norm in cls._adapters:
            return cls._adapters[norm]
        target = cls._aliases.get(norm)
        if target and target in cls._adapters:
            return cls._adapters[target]
        return cls._adapters["COMING_SOON_ADAPTER"]

    @classmethod
    def list_registered(cls) -> List[Dict[str, Any]]:
        return [
            {
                "driver_key": key,
                "display_name": adapter.display_name,
                "protocol_label": adapter.protocol_label,
                "integration_status": "READY" if adapter.is_implemented else "COMING_SOON",
            }
            for key, adapter in cls._adapters.items()
        ]


register_adapter = AdapterRegistry.register
