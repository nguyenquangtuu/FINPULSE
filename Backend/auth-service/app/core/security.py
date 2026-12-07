import datetime
import hashlib
import hmac
import secrets
import string
import uuid
from typing import Optional
import jwt
from fastapi import Depends, Header, status
from app.core.config import settings
from app.core.errors import AppError


def generate_otp(length: int = 6) -> str:
    """Cryptographically secure 6-digit OTP using secrets (CSPRNG)."""
    return "".join(secrets.choice(string.digits) for _ in range(length))


def hash_otp(email: str, otp_code: str) -> str:
    """HMAC-SHA256 keyed with JWT_SECRET and bound to lowercase email so DB never stores plaintext OTPs."""
    msg = f"{email.strip().lower()}:{otp_code.strip()}".encode("utf-8")
    return hmac.new(settings.JWT_SECRET.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def create_access_token(user_id: str, email: str, role: str, session_id: Optional[str] = None) -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    expire = now + datetime.timedelta(minutes=settings.JWT_ACCESS_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": expire,
    }
    if session_id:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    expire = now + datetime.timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS)
    payload = {
        "sub": user_id,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_ws_ticket(user_id: str, email: str, role: str, session_id: Optional[str] = None, ttl_seconds: int = 30) -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    expire = now + datetime.timedelta(seconds=ttl_seconds)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "type": "ws_ticket",
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": expire,
    }
    if session_id:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise AppError("TOKEN_EXPIRED", "Token has expired", status_code=status.HTTP_401_UNAUTHORIZED)
    except jwt.InvalidTokenError:
        raise AppError("TOKEN_INVALID", "Invalid token signature", status_code=status.HTTP_401_UNAUTHORIZED)


def verify_internal_key(x_internal_service_key: Optional[str] = Header(None)):
    if not x_internal_service_key or not hmac.compare_digest(
        x_internal_service_key, settings.INTERNAL_SERVICE_KEY
    ):
        raise AppError("FORBIDDEN", "Invalid internal service token", status_code=status.HTTP_403_FORBIDDEN)


def get_current_user_claims(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
    x_user_email: Optional[str] = Header(None),
    x_internal_service_key: Optional[str] = Header(None),
) -> dict:
    if x_user_id and x_internal_service_key and hmac.compare_digest(
        x_internal_service_key, settings.INTERNAL_SERVICE_KEY
    ):
        sid = None
        if authorization and authorization.startswith("Bearer "):
            try:
                raw_claims = decode_token(authorization.split(" ", 1)[1].strip())
                sid = raw_claims.get("sid")
            except Exception:
                sid = None
        return {"sub": x_user_id, "role": x_user_role or "USER", "email": x_user_email or "", "sid": sid}
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("UNAUTHORIZED", "Missing or invalid authorization header", status_code=status.HTTP_401_UNAUTHORIZED)
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_token(token)
    if claims.get("type") != "access":
        raise AppError("INVALID_TOKEN_TYPE", "Access token required", status_code=status.HTTP_401_UNAUTHORIZED)
    return claims


def require_admin_claims(claims: dict = Depends(get_current_user_claims)) -> dict:
    if claims.get("role") != "ADMIN":
        raise AppError("FORBIDDEN", "Yêu cầu quyền Quản trị viên (ADMIN)", status_code=status.HTTP_403_FORBIDDEN)
    return claims
