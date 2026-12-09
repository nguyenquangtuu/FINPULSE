import hmac
from typing import Optional
from fastapi import Depends, Header, status
import jwt
from app.core.config import settings
from app.core.errors import AppError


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
    # ONLY trust Gateway-injected identity headers when accompanied by the cryptographic internal service key!
    if x_user_id and x_internal_service_key and hmac.compare_digest(
        x_internal_service_key, settings.INTERNAL_SERVICE_KEY
    ):
        return {"sub": x_user_id, "role": x_user_role or "USER", "email": x_user_email or ""}

    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("UNAUTHORIZED", "Missing authorization credentials", status_code=status.HTTP_401_UNAUTHORIZED)
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise AppError("TOKEN_EXPIRED", "Token has expired", status_code=status.HTTP_401_UNAUTHORIZED)
    except Exception:
        raise AppError("INVALID_TOKEN", "Invalid or expired token", status_code=status.HTTP_401_UNAUTHORIZED)
    if claims.get("type") != "access":
        raise AppError("INVALID_TOKEN_TYPE", "Access token required", status_code=status.HTTP_401_UNAUTHORIZED)
    return claims


def require_admin_claims(claims: dict = Depends(get_current_user_claims)) -> dict:
    if str(claims.get("role", "")).upper() != "ADMIN":
        raise AppError("FORBIDDEN", "Chỉ Quản trị viên (ADMIN) mới có quyền thực hiện thao tác này", status_code=403)
    return claims
