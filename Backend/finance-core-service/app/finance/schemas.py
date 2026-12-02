from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal

class TransactionCreate(BaseModel):
    category_id: Optional[str] = None
    wallet_id: Optional[str] = None
    amount: Decimal = Field(..., gt=0, description="Số tiền phát sinh bắt buộc phải lớn hơn 0 (BR-04)")
    type: str = Field(..., pattern="^(INCOME|EXPENSE|TRANSFER)$")
    transaction_date: Optional[datetime] = None
    note: Optional[str] = ""
    attachment_id: Optional[str] = None
    to_wallet_id: Optional[str] = None
    source: Optional[str] = Field("MANUAL", pattern="^(MANUAL|RECURRING|OCR|SEPAY_BANKHUB)$")

class TransactionUpdate(BaseModel):
    category_id: Optional[str] = None
    wallet_id: Optional[str] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    type: Optional[str] = Field(None, pattern="^(INCOME|EXPENSE|TRANSFER)$")
    transaction_date: Optional[datetime] = None
    note: Optional[str] = None
    attachment_id: Optional[str] = None
    to_wallet_id: Optional[str] = None

class TransactionResponse(BaseModel):
    transaction_id: str
    user_id: str
    category_id: Optional[str] = None
    wallet_id: Optional[str] = None
    to_wallet_id: Optional[str] = None
    attachment_id: Optional[str] = None
    amount: Decimal
    type: str
    transaction_date: datetime
    note: Optional[str] = None
    is_recurring: bool = False
    recurring_id: Optional[str] = None
    source: str = "MANUAL"
    external_tx_id: Optional[str] = None
    status: str
    created_at: Optional[datetime] = None

class WalletCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    wallet_type: str = Field("CASH", pattern="^(CASH|BANK|E_WALLET|SAVINGS|OTHER)$")
    initial_balance: Decimal = Decimal(0)
    currency: str = "VND"
    icon: Optional[str] = "Wallet"
    color: Optional[str] = "#10B981"
    is_default: bool = False
    bank_brand: Optional[str] = Field(None, max_length=50)

class WalletUpdate(BaseModel):
    name: Optional[str] = None
    wallet_type: Optional[str] = Field(None, pattern="^(CASH|BANK|E_WALLET|SAVINGS|OTHER)$")
    icon: Optional[str] = None
    color: Optional[str] = None
    is_default: Optional[bool] = None
    bank_brand: Optional[str] = Field(None, max_length=50)

class WalletResponse(BaseModel):
    wallet_id: str
    user_id: str
    name: str
    wallet_type: str
    balance: Decimal
    initial_balance: Decimal
    currency: str
    icon: Optional[str] = None
    color: Optional[str] = None
    is_default: bool
    status: str
    sync_provider: str = "MANUAL"
    external_account_id: Optional[str] = None
    bank_brand: Optional[str] = None
    account_number_masked: Optional[str] = None
    sync_status: str = "NONE"
    last_synced_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

class InternalBankWalletLinkRequest(BaseModel):
    user_id: str
    external_account_id: str
    bank_brand: str
    account_number_masked: str
    account_holder_name: Optional[str] = None
    wallet_id: Optional[str] = None
    initial_balance: Decimal = Decimal(0)

class InternalBankWalletStatusUpdate(BaseModel):
    user_id: str
    external_account_id: str
    sync_status: str = Field(..., pattern="^(NONE|CONNECTED|INACTIVE|UNLINKED)$")
    last_synced_at: Optional[datetime] = None

class InternalBankTransactionSyncRequest(BaseModel):
    user_id: str
    external_account_id: str
    external_tx_id: str
    amount: Decimal = Field(..., gt=0)
    type: str = Field(..., pattern="^(INCOME|EXPENSE)$")
    transaction_date: datetime
    category_id: Optional[str] = None
    note: Optional[str] = ""
    raw_data: Optional[dict] = None

class TransferCreate(BaseModel):
    from_wallet_id: str
    to_wallet_id: str
    amount: Decimal = Field(..., gt=0)
    transaction_date: Optional[datetime] = None
    note: Optional[str] = ""

class BudgetCreate(BaseModel):
    category_id: Optional[str] = None # None means overall total spending budget
    amount_limit: Decimal = Field(..., gt=0)
    period: str = Field("MONTH", pattern="^(WEEK|MONTH|YEAR)$")
    start_date: date
    end_date: date

class BudgetUpdate(BaseModel):
    category_id: Optional[str] = None
    amount_limit: Optional[Decimal] = Field(None, gt=0)
    period: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

class BudgetResponse(BaseModel):
    budget_id: str
    user_id: str
    category_id: Optional[str] = None
    amount_limit: Decimal
    period: str
    start_date: date
    end_date: date
    spent_amount: Decimal = Decimal(0)
    remaining_amount: Decimal = Decimal(0)
    percentage: float = 0.0
    alert_threshold_80: bool = False
    alert_threshold_90: bool = False
    alert_threshold_100: bool = False

class RecurringRuleCreate(BaseModel):
    category_id: str
    wallet_id: Optional[str] = None
    amount: Decimal = Field(..., gt=0)
    type: str = Field(..., pattern="^(INCOME|EXPENSE)$")
    frequency: str = Field(..., pattern="^(DAILY|WEEKLY|MONTHLY)$")
    next_run_date: date
    note: Optional[str] = ""

class RecurringRuleUpdate(BaseModel):
    category_id: Optional[str] = None
    wallet_id: Optional[str] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    type: Optional[str] = Field(None, pattern="^(INCOME|EXPENSE)$")
    frequency: Optional[str] = Field(None, pattern="^(DAILY|WEEKLY|MONTHLY)$")
    next_run_date: Optional[date] = None
    note: Optional[str] = None
    is_active: Optional[bool] = None

class RecurringRuleResponse(BaseModel):
    recurring_id: str
    user_id: str
    category_id: str
    wallet_id: Optional[str] = None
    amount: Decimal
    type: str
    frequency: str
    next_run_date: date
    note: Optional[str] = None
    is_active: bool
