from pydantic import BaseModel, Field, field_validator
from typing import Optional, Any
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

class BudgetAlertPayload(BaseModel):
    user_id: str
    budget_id: str
    category_name: str
    threshold: int
    current_spent: float
    amount_limit: float
    percentage: float

class ReminderPayload(BaseModel):
    user_id: Optional[str] = None
    title: str
    content: str

class NotificationResponse(BaseModel):
    notification_id: str
    user_id: str
    type: str
    title: str
    content: str
    data: Optional[Any] = None
    is_read: bool
    created_at: Optional[datetime] = None

class NotificationPreferenceUpdate(BaseModel):
    email_alerts_enabled: Optional[bool] = None
    daily_reminder_enabled: Optional[bool] = None
    daily_reminder_time: Optional[str] = Field(None, pattern=r"^\d{2}:\d{2}$")
    timezone: Optional[str] = Field(None, min_length=1, max_length=64)

    @field_validator("daily_reminder_time")
    @classmethod
    def validate_daily_reminder_time(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            datetime.strptime(value, "%H:%M")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            try:
                ZoneInfo(value)
            except ZoneInfoNotFoundError as exc:
                raise ValueError("Unknown timezone") from exc
        return value
