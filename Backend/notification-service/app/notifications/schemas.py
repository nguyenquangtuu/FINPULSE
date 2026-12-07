from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime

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

class SystemBroadcastPayload(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=5, max_length=3000)
    send_email: bool = False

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
    alert_threshold: Optional[int] = Field(default=None, ge=1, le=100)
    daily_reminder_enabled: Optional[bool] = None
    daily_reminder_time: Optional[str] = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")

class InitPreferencesPayload(BaseModel):
    alert_threshold: int = Field(default=80, ge=1, le=100)
    daily_reminder_time: str = Field(default="20:00", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")

class DirectUserNotificationPayload(BaseModel):
    user_id: str
    type: str = Field(default="REMINDER", pattern="^(BUDGET_WARNING|REMINDER|SYSTEM)$")
    title: str = Field(..., min_length=2, max_length=255)
    content: str = Field(..., min_length=2, max_length=3000)
