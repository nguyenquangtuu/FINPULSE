import re
from pydantic import AnyHttpUrl, BaseModel, Field, TypeAdapter, field_validator
from typing import Optional
from datetime import datetime

EMAIL_REGEX = re.compile(r"^[\w\.\+\-]+@[a-zA-Z0-9\.\-]+\.[a-zA-Z0-9\.\-]+$")
AVATAR_URL_ADAPTER = TypeAdapter(AnyHttpUrl)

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

class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    currency: Optional[str] = Field(None, pattern="^(VND|USD)$")
    avatar_url: Optional[str] = Field(None, max_length=500)

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if not value:
            return value
        try:
            parsed = AVATAR_URL_ADAPTER.validate_python(value)
        except ValueError as exc:
            raise ValueError("Avatar URL must be a valid HTTPS URL") from exc
        if parsed.scheme != "https" or parsed.username or parsed.password:
            raise ValueError("Avatar URL must be a valid HTTPS URL")
        return str(parsed)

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
