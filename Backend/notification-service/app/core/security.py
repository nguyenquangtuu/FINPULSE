from typing import Optional
from fastapi import Depends, Header, HTTPException, status
import jwt
from app.core.config import settings
from app.core.errors import AppError

def get_current_user_claims(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None),
    x_user_role: Optional[str] = Header(None),
    x_user_email: Optional[str] = Header(None),
) -> dict:
    if x_user_id:
        return {"sub": x_user_id, "role": x_user_role or "USER", "email": x_user_email or ""}
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("UNAUTHORIZED", "Missing authorization credentials", status_code=status.HTTP_401_UNAUTHORIZED)
    token = authorization.split(" ")[1]
    return decode_token(token)

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except Exception:
        raise AppError("INVALID_TOKEN", "Invalid or expired token", status_code=status.HTTP_401_UNAUTHORIZED)

def verify_internal_key(x_internal_service_key: Optional[str] = Header(None)):
    if not x_internal_service_key or x_internal_service_key != settings.INTERNAL_SERVICE_KEY:
        raise AppError("FORBIDDEN", "Invalid internal service token", status_code=status.HTTP_403_FORBIDDEN)

def require_admin_claims(claims: dict = Depends(get_current_user_claims)) -> dict:
    if claims.get("role") != "ADMIN":
        raise AppError("FORBIDDEN", "Yêu cầu quyền Quản trị viên (ADMIN)", status_code=status.HTTP_403_FORBIDDEN)
    return claims
