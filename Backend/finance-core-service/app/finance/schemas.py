from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
import re


def _normalize_account_number(value: Optional[str]) -> Optional[str]:
    """Chuẩn hoá số tài khoản: bỏ khoảng trắng/dấu gạch, chỉ giữ chữ số.

    - Chuỗi rỗng -> None (không lưu số tài khoản).
    - Độ dài hợp lệ 4..25 chữ số (STK ngân hàng VN thường 6-19, số điện thoại ví 10).
    """
    if value is None:
        return None
    digits = re.sub(r"\D", "", str(value))
    if not digits:
        return None
    if len(digits) < 4:
        raise ValueError("Số tài khoản phải có ít nhất 4 chữ số")
    if len(digits) > 25:
        raise ValueError("Số tài khoản tối đa 25 chữ số")
    return digits

UUID_REGEX = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _validate_optional_uuid(val: Optional[str], field_label: str) -> Optional[str]:
    if val is None or val == "":
        return None
    s = str(val).strip()
    if not UUID_REGEX.match(s):
        raise ValueError(f"{field_label} không đúng định dạng UUID hợp lệ")
    return s


class TransactionCreate(BaseModel):
    category_id: Optional[str] = None
    wallet_id: Optional[str] = None
    amount: Decimal = Field(..., gt=0, description="Số tiền phát sinh bắt buộc phải lớn hơn 0 (BR-04)")
    type: str = Field(..., pattern="^(INCOME|EXPENSE|TRANSFER)$")
    transaction_date: Optional[datetime] = None
    note: Optional[str] = ""
    attachment_id: Optional[str] = None
    to_wallet_id: Optional[str] = None

    @field_validator("category_id")
    @classmethod
    def _chk_cat_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã danh mục")

    @field_validator("wallet_id", "to_wallet_id")
    @classmethod
    def _chk_wallet_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã ví")

    @field_validator("attachment_id")
    @classmethod
    def _chk_att_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã chứng từ")


class TransactionUpdate(BaseModel):
    category_id: Optional[str] = None
    wallet_id: Optional[str] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    type: Optional[str] = Field(None, pattern="^(INCOME|EXPENSE|TRANSFER)$")
    transaction_date: Optional[datetime] = None
    note: Optional[str] = None
    attachment_id: Optional[str] = None
    to_wallet_id: Optional[str] = None

    @field_validator("category_id")
    @classmethod
    def _chk_cat_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã danh mục")

    @field_validator("wallet_id", "to_wallet_id")
    @classmethod
    def _chk_wallet_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã ví")

    @field_validator("attachment_id")
    @classmethod
    def _chk_att_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã chứng từ")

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
    status: str
    created_at: Optional[datetime] = None

class WalletCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    wallet_type: str = Field("CASH", pattern="^(CASH|BANK|E_WALLET|SAVINGS|OTHER)$")
    initial_balance: Decimal = Field(Decimal(0), ge=0)
    currency: str = Field("VND", pattern="^VND$")
    icon: Optional[str] = "Wallet"
    color: Optional[str] = "#10B981"
    account_number: Optional[str] = Field(
        None,
        description="Số tài khoản ngân hàng / số điện thoại ví điện tử (chỉ chữ số, 4-25 ký tự)",
    )
    is_default: bool = False

    @field_validator("account_number")
    @classmethod
    def _validate_account_number(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_account_number(value)

class WalletUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    wallet_type: Optional[str] = Field(None, pattern="^(CASH|BANK|E_WALLET|SAVINGS|OTHER)$")
    icon: Optional[str] = None
    color: Optional[str] = None
    account_number: Optional[str] = Field(
        None,
        description="Số tài khoản ngân hàng / số điện thoại ví điện tử (gửi null để xoá)",
    )
    is_default: Optional[bool] = None

    @field_validator("account_number")
    @classmethod
    def _validate_account_number(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_account_number(value)

class WalletAdjustBalance(BaseModel):
    actual_balance: Decimal = Field(..., ge=0, description="Số dư thực tế cần đối soát (>= 0)")
    note: Optional[str] = ""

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
    account_number: Optional[str] = None
    linked_app_id: Optional[str] = None
    linked_connection_id: Optional[str] = None
    is_default: bool
    status: str
    created_at: Optional[datetime] = None


class InternalWalletIntegrationLinkRequest(BaseModel):
    user_id: str
    connection_id: str
    app_id: str
    target_wallet_id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=100)
    wallet_type: str = Field("BANK", pattern="^(CASH|BANK|E_WALLET|SAVINGS|OTHER)$")
    icon: Optional[str] = "Building2"
    color: Optional[str] = "#2563EB"
    account_number: Optional[str] = None
    initial_balance: Decimal = Field(Decimal(0), ge=0)


class InternalExternalTransactionIngestRequest(BaseModel):
    user_id: str
    wallet_id: Optional[str] = None
    category_id: Optional[str] = None
    amount: Decimal = Field(..., gt=0)
    type: str = Field(..., pattern="^(INCOME|EXPENSE)$")
    transaction_date: Optional[datetime] = None
    note: str = Field("", max_length=500)
    idempotency_key: str = Field(..., min_length=3, max_length=64)
    adjust_wallet_balance: bool = True


class InternalTransactionMatchRequest(BaseModel):
    user_id: str
    amount: Decimal = Field(..., gt=0)
    reference_date: Optional[datetime] = None
    window_days: int = Field(3, ge=1, le=14)
    hints: list[str] = Field(default_factory=list)


class InternalWalletBalanceReconcileRequest(BaseModel):
    user_id: str
    actual_balance: Decimal = Field(..., ge=0)
    note: Optional[str] = ""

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
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    @field_validator("category_id")
    @classmethod
    def _chk_budget_cat_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã danh mục")

    @model_validator(mode="after")
    def _validate_budget_dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("Ngày kết thúc ngân sách phải lớn hơn hoặc bằng ngày bắt đầu")
        return self

class BudgetUpdate(BaseModel):
    category_id: Optional[str] = None
    amount_limit: Optional[Decimal] = Field(None, gt=0)
    period: Optional[str] = Field(None, pattern="^(WEEK|MONTH|YEAR)$")
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    @field_validator("category_id")
    @classmethod
    def _chk_budget_cat_uuid(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_uuid(v, "Mã danh mục")

    @model_validator(mode="after")
    def _validate_budget_dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("Ngày kết thúc ngân sách phải lớn hơn hoặc bằng ngày bắt đầu")
        return self

class BudgetResponse(BaseModel):
    cycle_id: Optional[str] = None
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

class RecurringRuleCreate(BaseModel):
    category_id: str
    wallet_id: Optional[str] = None
    amount: Decimal = Field(..., gt=0)
    type: str = Field(..., pattern="^(INCOME|EXPENSE)$")
    frequency: str = Field(..., pattern="^(DAILY|WEEKLY|MONTHLY)$")
    next_run_date: date
    note: Optional[str] = ""

class RecurringRuleUpdate(BaseModel):
    wallet_id: Optional[str] = None
    category_id: Optional[str] = None
    amount: Optional[Decimal] = Field(default=None, gt=0)
    type: Optional[str] = Field(default=None, pattern="^(INCOME|EXPENSE)$")
    frequency: Optional[str] = Field(default=None, pattern="^(DAILY|WEEKLY|MONTHLY)$")
    next_run_date: Optional[date] = None
    note: Optional[str] = None
    is_active: Optional[bool] = None

class RecurringRuleResponse(BaseModel):
    recurring_id: str
    user_id: str
    wallet_id: Optional[str] = None
    category_id: str
    amount: Decimal
    type: str
    frequency: str
    next_run_date: date
    note: Optional[str] = None
    is_active: bool
