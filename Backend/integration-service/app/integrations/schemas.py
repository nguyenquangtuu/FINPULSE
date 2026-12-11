from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LinkFieldDef(BaseModel):
    key: str = Field(..., min_length=1, max_length=50)
    label: str = Field(..., min_length=1, max_length=120)
    type: str = Field("text", pattern="^(text|digits|password)$")
    placeholder: Optional[str] = ""
    required: bool = True


class SecretFieldDef(BaseModel):
    key: str = Field(..., min_length=1, max_length=50)
    label: str = Field(..., min_length=1, max_length=120)
    is_secret: bool = True
    placeholder: Optional[str] = ""


class CreateConnectionRequest(BaseModel):
    app_id: str = Field(..., min_length=2, max_length=60)
    provider_code: Optional[str] = Field(None, max_length=30)
    account_identifier: str = Field(..., min_length=2, max_length=80)
    label: Optional[str] = Field(None, max_length=120)
    target_wallet_id: Optional[str] = Field(None, max_length=36)
    initial_balance: Decimal = Field(default=Decimal("0"), ge=0)
    metadata: Optional[Dict[str, Any]] = None
    connection_secrets: Optional[Dict[str, str]] = None


class UpdateConnectionRequest(BaseModel):
    label: Optional[str] = Field(None, max_length=120)
    status: Optional[str] = Field(None, pattern="^(ACTIVE|PAUSED)$")
    auto_record_mode: Optional[str] = Field(None, pattern="^(AUTO|MANUAL)$")
    default_expense_wallet_id: Optional[str] = Field(None, max_length=36)
    metadata: Optional[Dict[str, Any]] = None


class RelinkConnectionRequest(BaseModel):
    account_identifier: Optional[str] = Field(None, min_length=2, max_length=80)
    label: Optional[str] = Field(None, max_length=120)
    metadata: Optional[Dict[str, Any]] = None
    connection_secrets: Optional[Dict[str, str]] = None


class AdminAppCreateRequest(BaseModel):
    app_id: str = Field(..., min_length=2, max_length=60, pattern="^[a-z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=120)
    vendor: str = Field("FINPULSE Hub", min_length=1, max_length=100)
    app_group: str = Field("BANKING", pattern="^(BANKING|E_WALLET|UTILITY_BILL)$")
    driver_key: str = Field("GENERIC_DRIVER", min_length=2, max_length=50)
    description: Optional[str] = Field("", max_length=1000)
    badge_text: Optional[str] = Field("Tích hợp", max_length=50)
    brand_color: str = Field("#10B981", max_length=20)
    supports_all_providers: bool = False
    provider_codes: List[str] = Field(default_factory=list)
    creates_wallet: bool = True
    identifier_mask_mode: str = Field("LAST4", pattern="^(LAST4|MIDDLE|NONE)$")
    link_fields: Optional[List[LinkFieldDef]] = None
    secret_fields: Optional[List[SecretFieldDef]] = None
    public_config: Optional[Dict[str, Any]] = None
    secrets: Optional[Dict[str, str]] = None
    is_enabled: bool = True
    display_order: int = Field(100, ge=0, le=9999)


class AdminAppUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    vendor: Optional[str] = Field(None, min_length=1, max_length=100)
    app_group: Optional[str] = Field(None, pattern="^(BANKING|E_WALLET|UTILITY_BILL)$")
    driver_key: Optional[str] = Field(None, min_length=2, max_length=50)
    description: Optional[str] = Field(None, max_length=1000)
    badge_text: Optional[str] = Field(None, max_length=50)
    brand_color: Optional[str] = Field(None, max_length=20)
    supports_all_providers: Optional[bool] = None
    provider_codes: Optional[List[str]] = None
    creates_wallet: Optional[bool] = None
    identifier_mask_mode: Optional[str] = Field(None, pattern="^(LAST4|MIDDLE|NONE)$")
    link_fields: Optional[List[LinkFieldDef]] = None
    secret_fields: Optional[List[SecretFieldDef]] = None
    public_config: Optional[Dict[str, Any]] = None
    secrets: Optional[Dict[str, Optional[str]]] = None
    clear_secret_keys: Optional[List[str]] = None
    is_enabled: Optional[bool] = None
    display_order: Optional[int] = Field(None, ge=0, le=9999)


class InboundSyncItemPayload(BaseModel):
    external_item_id: str = Field(..., min_length=1, max_length=100)
    item_kind: str = Field("BILL", pattern="^(BILL|TRANSACTION)$")
    title: str = Field(..., min_length=1, max_length=255)
    period_label: Optional[str] = Field(None, max_length=60)
    amount: Decimal = Field(..., gt=0)
    item_status: str = Field("UNPAID", min_length=2, max_length=30)
    occurred_or_due_at: Optional[str] = Field(None, max_length=40)
    raw_payload: Optional[Dict[str, Any]] = None


class InboundWebhookPushRequest(BaseModel):
    account_identifier: str = Field(..., min_length=2, max_length=80)
    provider_code: Optional[str] = Field(None, max_length=30)
    items: List[InboundSyncItemPayload] = Field(..., min_length=1, max_length=100)


class RecordSyncedBillExpenseRequest(BaseModel):
    wallet_id: Optional[str] = Field(None, max_length=36)
    category_id: Optional[str] = Field(None, max_length=36)
    note: Optional[str] = Field(None, max_length=300)
    adjust_wallet_balance: Optional[bool] = None
    force_create: bool = False


class BatchRecordBillsRequest(BaseModel):
    item_ids: List[str] = Field(..., min_length=1, max_length=100)
    wallet_id: Optional[str] = Field(None, max_length=36)
    adjust_wallet_balance: Optional[bool] = None
    force_create: bool = False


class UpdateItemResolutionRequest(BaseModel):
    resolution: str = Field(..., pattern="^(PENDING|IGNORED)$")
