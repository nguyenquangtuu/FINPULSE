from pydantic import BaseModel, Field
from typing import Optional, List
from decimal import Decimal


class LinkTokenRequest(BaseModel):
    purpose: str = Field(
        "LINK_BANK_ACCOUNT",
        pattern="^(LINK_BANK_ACCOUNT|UNLINK_BANK_ACCOUNT|REACTIVATE_BANK_ACCOUNT)$",
    )
    target_wallet_id: Optional[str] = None
    connection_id: Optional[str] = None
    redirect_uri: Optional[str] = None


class SandboxMockTransactionRequest(BaseModel):
    connection_id: str
    transfer_type: str = Field("in", pattern="^(in|out|credit|debit)$")
    amount: Decimal = Field(..., gt=0)
    content: str = Field("Chuyen khoan ngan hang", min_length=1, max_length=500)


class WebhookSetupRequest(BaseModel):
    webhook_url: Optional[str] = None
    allow_events: List[str] = ["*"]
