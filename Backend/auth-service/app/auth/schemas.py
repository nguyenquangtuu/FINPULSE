import re
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime

EMAIL_REGEX = re.compile(r"^[\w\.\+\-]+@[a-zA-Z0-9\.\-]+\.[a-zA-Z0-9\.\-]+$")

class EmailBase(BaseModel):
    email: str = Field(..., description="Địa chỉ email")

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_REGEX.match(v):
            raise ValueError("Địa chỉ email không đúng định dạng")
        return v

class RegisterRequest(EmailBase):
    full_name: str = Field(..., min_length=2, max_length=150)

class LoginRequest(EmailBase):
    pass

class VerifyOtpRequest(EmailBase):
    otp_code: str = Field(..., min_length=6, max_length=6)
    device_info: Optional[str] = "Web Browser"

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None

class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    currency: Optional[str] = Field(None, pattern="^VND$")
    avatar_url: Optional[str] = None

class AdminUpdateUserStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(ACTIVE|LOCKED)$")

class AdminCreateUserRequest(EmailBase):
    full_name: str = Field(..., min_length=2, max_length=150)
    role: str = Field("USER", pattern="^(USER|ADMIN)$")

class AdminUpdateUserRoleRequest(BaseModel):
    role: str = Field(..., pattern="^(USER|ADMIN)$")

class AdminUpdateUserEmailRequest(EmailBase):
    pass

class AdminSystemSettingsUpdateRequest(BaseModel):
    allow_registration: Optional[bool] = None
    default_alert_threshold: Optional[int] = Field(None, ge=50, le=100)
    default_reminder_time: Optional[str] = Field(None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    max_attachment_size_mb: Optional[int] = Field(None, ge=1, le=20)

    @field_validator("default_alert_threshold")
    @classmethod
    def validate_threshold_choice(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v not in (50, 70, 80, 90, 100):
            raise ValueError("Mốc cảnh báo mặc định phải thuộc 50, 70, 80, 90 hoặc 100%")
        return v

class InternalAuditLogRequest(BaseModel):
    admin_id: Optional[str] = None
    admin_email: str
    action: str = Field(..., max_length=64)
    target_type: str = Field(..., max_length=64)
    target_label: Optional[str] = Field(None, max_length=255)
    detail: Optional[str] = Field(None, max_length=500)
    ip_address: Optional[str] = None

class UserResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    status: str
    role: str
    currency: str
    avatar_url: Optional[str] = None
    created_at: Optional[datetime] = None

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    user: UserResponse
