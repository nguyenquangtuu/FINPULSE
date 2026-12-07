import hmac
from typing import Optional
from fastapi import Depends, Header, status
import jwt
from app.core.config import settings
from app.core.errors import AppError


def decode_token(token: str, expected_type: Optional[str] = "access") -> dict:
    try:
        claims = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise AppError("TOKEN_EXPIRED", "Token has expired", status_code=status.HTTP_401_UNAUTHORIZED)
    except Exception:
        raise AppError("INVALID_TOKEN", "Invalid or expired token", status_code=status.HTTP_401_UNAUTHORIZED)
    tok_type = claims.get("type")
    if expected_type == "ws_or_access":
        if tok_type not in ("access", "ws_ticket"):
            raise AppError("INVALID_TOKEN_TYPE", "Access token or WS ticket required", status_code=status.HTTP_401_UNAUTHORIZED)
    elif expected_type and tok_type != expected_type:
        raise AppError("INVALID_TOKEN_TYPE", "Access token required", status_code=status.HTTP_401_UNAUTHORIZED)
    return claims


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
        return {"sub": x_user_id, "role": x_user_role or "USER", "email": x_user_email or ""}

    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("UNAUTHORIZED", "Missing authorization credentials", status_code=status.HTTP_401_UNAUTHORIZED)
    token = authorization.split(" ", 1)[1].strip()
    return decode_token(token, expected_type="access")


def require_admin_claims(claims: dict = Depends(get_current_user_claims)) -> dict:
    if claims.get("role") != "ADMIN":
        raise AppError("FORBIDDEN", "Yêu cầu quyền Quản trị viên (ADMIN)", status_code=status.HTTP_403_FORBIDDEN)
    return claims
