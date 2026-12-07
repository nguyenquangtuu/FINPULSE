import csv
import hmac
import io
import ipaddress
from typing import Optional
from fastapi.encoders import jsonable_encoder
from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from app.auth.schemas import (
    RegisterRequest,
    LoginRequest,
    VerifyOtpRequest,
    RefreshTokenRequest,
    LogoutRequest,
    UpdateProfileRequest,
    AdminUpdateUserStatusRequest,
    AdminCreateUserRequest,
    AdminUpdateUserRoleRequest,
    AdminUpdateUserEmailRequest,
    AdminSystemSettingsUpdateRequest,
    InternalAuditLogRequest,
)
from app.auth.service import AuthService
from app.auth.repository import AuthRepository
from app.core.config import settings
from app.core.security import (
    create_ws_ticket,
    get_current_user_claims,
    require_admin_claims,
    verify_internal_key,
)
from app.core.errors import success, AppError

router = APIRouter()
REFRESH_COOKIE_NAME = "finpulse_rt"


def _parse_trusted_networks(spec: str):
    nets = []
    for part in (spec or "").split(","):
        p = part.strip()
        if not p:
            continue
        try:
            if "/" in p:
                nets.append(ipaddress.ip_network(p, strict=False))
            else:
                addr = ipaddress.ip_address(p)
                nets.append(ipaddress.ip_network(f"{addr}/{addr.max_prefixlen}", strict=False))
        except ValueError:
            continue
    return nets


_TRUSTED_NETWORKS = _parse_trusted_networks(settings.TRUSTED_PROXIES)


def _client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "127.0.0.1"
    internal_key = request.headers.get("X-Internal-Service-Key")
    is_trusted = bool(
        internal_key and hmac.compare_digest(internal_key, settings.INTERNAL_SERVICE_KEY)
    )
    if not is_trusted:
        if peer == "localhost":
            is_trusted = True
        else:
            try:
                addr = ipaddress.ip_address(peer)
                is_trusted = any(addr in net for net in _TRUSTED_NETWORKS)
            except ValueError:
                is_trusted = False
    if is_trusted:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()[:50]
    return peer[:50]


def _set_refresh_cookie(resp: Response, refresh_token: str, request: Request):
    proto = (request.headers.get("X-Forwarded-Proto") or request.url.scheme or "http").lower()
    is_secure = proto == "https" or settings.APP_ENV.lower() == "production"
    resp.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.JWT_REFRESH_EXPIRE_DAYS * 86400,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        path="/api/auth",
    )


def _clear_refresh_cookie(resp: Response):
    resp.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/auth")


@router.post("/register-request")
async def register_request(payload: RegisterRequest):
    result = await AuthService.request_register(payload.email, payload.full_name)
    return success(data=result, message="Yêu cầu đăng ký đã được tiếp nhận")


@router.post("/login-request")
async def login_request(payload: LoginRequest):
    result = await AuthService.request_login(payload.email)
    return success(data=result, message="Yêu cầu gửi OTP đăng nhập thành công")


@router.post("/verify-otp")
async def verify_otp(payload: VerifyOtpRequest, request: Request):
    result = await AuthService.verify_otp(
        email=payload.email,
        otp_code=payload.otp_code,
        device_info=payload.device_info or "Web Browser",
        ip_address=_client_ip(request),
    )
    resp = JSONResponse(content=jsonable_encoder(success(data=result, message="Xác thực đăng nhập thành công")))
    _set_refresh_cookie(resp, result["refresh_token"], request)
    return resp


@router.post("/refresh-token")
async def refresh_token(request: Request, payload: Optional[RefreshTokenRequest] = None):
    cookie_rt = request.cookies.get(REFRESH_COOKIE_NAME)
    body_rt = payload.refresh_token if payload else None
    effective_rt = cookie_rt or body_rt
    if not effective_rt:
        raise AppError("INVALID_TOKEN", "Không tìm thấy phiên đăng nhập cần làm mới", status_code=401)
    result = await AuthService.refresh_access_token(effective_rt, rotate=True)
    resp = JSONResponse(content=success(data=result, message="Làm mới token thành công"))
    if result.get("refresh_token"):
        _set_refresh_cookie(resp, result["refresh_token"], request)
    return resp


@router.post("/logout")
async def logout_session(request: Request, payload: Optional[LogoutRequest] = None):
    cookie_rt = request.cookies.get(REFRESH_COOKIE_NAME)
    body_rt = payload.refresh_token if payload else None
    for tok in {t for t in (cookie_rt, body_rt) if t}:
        await AuthRepository.revoke_session_by_token(tok)
    resp = JSONResponse(content=success(message="Đăng xuất và thu hồi phiên thành công"))
    _clear_refresh_cookie(resp)
    return resp


@router.post("/ws-ticket")
async def issue_ws_ticket(claims: dict = Depends(get_current_user_claims)):
    ticket = create_ws_ticket(
        user_id=claims["sub"],
        email=claims.get("email", ""),
        role=claims.get("role", "USER"),
        session_id=claims.get("sid"),
        ttl_seconds=30,
    )
    return success(data={"ticket": ticket, "expires_in": 30})

@router.get("/me")
async def get_my_profile(claims: dict = Depends(get_current_user_claims)):
    user = await AuthRepository.get_user_by_id(claims["sub"])
    if not user:
        raise AppError("USER_NOT_FOUND", "Không tìm thấy thông tin người dùng", status_code=404)
    return success(data=user)

@router.put("/me")
async def update_my_profile(
    payload: UpdateProfileRequest,
    claims: dict = Depends(get_current_user_claims),
):
    user = await AuthRepository.update_user(
        user_id=claims["sub"],
        full_name=payload.full_name,
        currency=payload.currency,
        avatar_url=payload.avatar_url,
    )
    return success(data=user, message="Cập nhật hồ sơ thành công")

@router.get("/sessions")
async def get_active_sessions(
    request: Request,
    claims: dict = Depends(get_current_user_claims),
    x_refresh_token: Optional[str] = Header(None),
):
    rt = x_refresh_token or request.cookies.get(REFRESH_COOKIE_NAME)
    sessions = await AuthRepository.list_active_sessions(
        claims["sub"],
        current_refresh_token=rt,
        current_session_id=claims.get("sid"),
    )
    return success(data=sessions)

@router.post("/sessions/{session_id}/revoke")
async def revoke_session(session_id: str, claims: dict = Depends(get_current_user_claims)):
    revoked = await AuthRepository.revoke_session(session_id, claims["sub"])
    if not revoked:
        raise AppError("SESSION_NOT_FOUND", "Không tìm thấy phiên đăng nhập cần thu hồi", status_code=404)
    return success(message="Thu hồi phiên đăng nhập thành công")

# --- ADMIN USER, POLICY & AUDIT MANAGEMENT ---
@router.get("/admin/users")
async def admin_list_users(
    keyword: Optional[str] = Query(None),
    role: Optional[str] = Query(None, pattern="^(USER|ADMIN)$"),
    status: Optional[str] = Query(None, pattern="^(ACTIVE|LOCKED|INACTIVE)$"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    claims: dict = Depends(require_admin_claims),
):
    data = await AuthRepository.list_users_for_admin(
        keyword=keyword,
        role=role,
        status=status,
        page=page,
        limit=limit,
    )
    return success(data=data)

@router.post("/admin/users")
async def admin_create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    created = await AuthService.admin_provision_user(
        full_name=payload.full_name,
        email=payload.email,
        role=payload.role,
    )
    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="CREATE_USER",
        target_type="USER",
        target_label=created["email"],
        detail=f"Cấp mới tài khoản vai trò {created['role']} và gửi email bàn giao",
        ip_address=_client_ip(request),
    )
    return success(data=created, message="Đã tạo tài khoản và gửi email hướng dẫn đăng nhập")

@router.put("/admin/users/{user_id}/email")
async def admin_update_user_email(
    user_id: str,
    payload: AdminUpdateUserEmailRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    try:
        res = await AuthRepository.update_user_email_atomic(user_id, payload.email)
    except ValueError as ve:
        if str(ve) == "EMAIL_EXISTS":
            raise AppError("EMAIL_EXISTS", "Địa chỉ email này đã thuộc về tài khoản khác", status_code=400)
        raise
    if not res:
        raise AppError("USER_NOT_FOUND", "Không tìm thấy tài khoản người dùng", status_code=404)
    old_email, updated = res
    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="CHANGE_EMAIL",
        target_type="USER",
        target_label=updated["email"],
        detail=f"Đổi email từ {old_email} sang {updated['email']} và thu hồi toàn bộ phiên cũ",
        ip_address=_client_ip(request),
    )
    return success(data=updated, message="Đã cập nhật email và thu hồi phiên đăng nhập cũ")

@router.put("/admin/users/{user_id}/status")
async def admin_update_user_status(
    user_id: str,
    payload: AdminUpdateUserStatusRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    if user_id == claims["sub"] and payload.status == "LOCKED":
        raise AppError("CANNOT_LOCK_SELF", "Quản trị viên không thể tự khóa tài khoản của chính mình", status_code=400)
    updated = await AuthRepository.update_user_status_atomic(user_id, payload.status)
    if not updated:
        raise AppError("USER_NOT_FOUND", "Không tìm thấy tài khoản người dùng", status_code=404)
    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="LOCK_USER" if payload.status == "LOCKED" else "UNLOCK_USER",
        target_type="USER",
        target_label=updated["email"],
        detail="Khóa tài khoản và thu hồi toàn bộ phiên" if payload.status == "LOCKED" else "Mở khóa tài khoản",
        ip_address=_client_ip(request),
    )
    return success(
        data=updated,
        message="Đã khóa tài khoản và thu hồi toàn bộ phiên đăng nhập" if payload.status == "LOCKED" else "Đã mở khóa tài khoản người dùng",
    )

@router.put("/admin/users/{user_id}/role")
async def admin_update_user_role(
    user_id: str,
    payload: AdminUpdateUserRoleRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    if user_id == claims["sub"] and payload.role != "ADMIN":
        raise AppError("CANNOT_DEMOTE_SELF", "Quản trị viên không thể tự hạ quyền của chính mình", status_code=400)
    updated = await AuthRepository.update_user_role_atomic(user_id, payload.role)
    if not updated:
        raise AppError("USER_NOT_FOUND", "Không tìm thấy tài khoản người dùng", status_code=404)
    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="CHANGE_ROLE",
        target_type="USER",
        target_label=updated["email"],
        detail=f"Chuyển vai trò sang {payload.role}",
        ip_address=_client_ip(request),
    )
    return success(data=updated, message="Đã cập nhật vai trò người dùng")

@router.post("/admin/users/{user_id}/revoke-sessions")
async def admin_revoke_user_sessions(
    user_id: str,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    user = await AuthRepository.get_user_by_id(user_id)
    if not user:
        raise AppError("USER_NOT_FOUND", "Không tìm thấy tài khoản người dùng", status_code=404)
    revoked_count = await AuthRepository.revoke_all_user_sessions(user_id)
    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="REVOKE_SESSIONS",
        target_type="USER",
        target_label=user["email"],
        detail=f"Thu hồi {revoked_count} phiên đang mở",
        ip_address=_client_ip(request),
    )
    return success(data={"revoked_count": revoked_count}, message="Đã thu hồi toàn bộ phiên đăng nhập của người dùng")

@router.delete("/admin/users/{user_id}")
async def admin_delete_user(
    user_id: str,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    if user_id == claims["sub"]:
        raise AppError("CANNOT_DELETE_SELF", "Quản trị viên không thể tự xóa tài khoản của chính mình", status_code=400)
    deleted_user = await AuthService.delete_user_distributed(user_id)
    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="DELETE_USER",
        target_type="USER",
        target_label=deleted_user["email"],
        detail="Xóa tài khoản và thu dọn toàn bộ dữ liệu liên dịch vụ",
        ip_address=_client_ip(request),
    )
    return success(message="Đã xóa vĩnh viễn tài khoản và dữ liệu liên quan")

@router.get("/admin/settings")
async def admin_get_system_settings(claims: dict = Depends(require_admin_claims)):
    data = await AuthRepository.get_system_settings()
    return success(data=data)

@router.put("/admin/settings")
async def admin_update_system_settings(
    payload: AdminSystemSettingsUpdateRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    updates = payload.model_dump(exclude_none=True)
    updated = await AuthRepository.update_system_settings(
        updates=updates,
        admin_id=claims["sub"],
    )
    parts = []
    if "allow_registration" in updates:
        parts.append("Mở đăng ký mới" if updates["allow_registration"] else "Đóng đăng ký mới")
    if "default_alert_threshold" in updates:
        parts.append(f"Ngưỡng cảnh báo mặc định {updates['default_alert_threshold']}%")
    if "default_reminder_time" in updates:
        parts.append(f"Giờ nhắc mặc định {updates['default_reminder_time']}")
    if "max_attachment_size_mb" in updates:
        parts.append(f"Tệp đính kèm tối đa {updates['max_attachment_size_mb']}MB")

    await AuthRepository.create_audit_log(
        admin_id=claims["sub"],
        admin_email=claims.get("email", "admin"),
        action="UPDATE_SETTINGS",
        target_type="SYSTEM",
        target_label="system_settings",
        detail="; ".join(parts) if parts else "Cập nhật chính sách hệ thống",
        ip_address=_client_ip(request),
    )
    return success(data=updated, message="Đã cập nhật chính sách hệ thống")

@router.get("/admin/audit-logs/export")
async def admin_export_audit_logs_csv(
    target_type: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    claims: dict = Depends(require_admin_claims),
):
    data = await AuthRepository.list_audit_logs(
        target_type=target_type,
        action=action,
        keyword=keyword,
        from_date=from_date,
        to_date=to_date,
        export_all=True,
    )
    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(["Thời gian", "Quản trị viên", "Mã thao tác", "Phân mục", "Đối tượng", "Chi tiết", "Địa chỉ IP"])

    def _safe_csv_cell(val) -> str:
        s = str(val or "")
        if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + s
        return s

    for row in data["items"]:
        writer.writerow([
            _safe_csv_cell(row.get("created_at")),
            _safe_csv_cell(row.get("admin_email")),
            _safe_csv_cell(row.get("action")),
            _safe_csv_cell(row.get("target_type")),
            _safe_csv_cell(row.get("target_label")),
            _safe_csv_cell(row.get("detail")),
            _safe_csv_cell(row.get("ip_address")),
        ])
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=FINPULSE_Nhat_Ky_Quan_Tri.csv"},
    )

@router.get("/admin/audit-logs")
async def admin_list_audit_logs(
    target_type: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    claims: dict = Depends(require_admin_claims),
):
    data = await AuthRepository.list_audit_logs(
        target_type=target_type,
        action=action,
        keyword=keyword,
        from_date=from_date,
        to_date=to_date,
        page=page,
        limit=limit,
    )
    return success(data=data)

# --- INTERNAL INTER-SERVICE ENDPOINTS ---
@router.get("/internal/settings", dependencies=[Depends(verify_internal_key)])
async def get_system_settings_internal():
    data = await AuthRepository.get_system_settings()
    return success(data=data)
@router.get("/internal/access-check", dependencies=[Depends(verify_internal_key)])
async def check_access_internal(
    user_id: str = Query(...),
    session_id: Optional[str] = Query(None),
):
    result = await AuthRepository.check_access_state(user_id=user_id, session_id=session_id)
    return success(data=result)

@router.post("/internal/audit-logs", dependencies=[Depends(verify_internal_key)])
async def create_audit_log_internal(payload: InternalAuditLogRequest):
    result = await AuthRepository.create_audit_log(
        admin_id=payload.admin_id,
        admin_email=payload.admin_email,
        action=payload.action,
        target_type=payload.target_type,
        target_label=payload.target_label,
        detail=payload.detail,
        ip_address=payload.ip_address,
    )
    return success(data=result)

@router.get("/internal/stats", dependencies=[Depends(verify_internal_key)])
async def get_auth_stats_internal():
    stats = await AuthRepository.get_platform_stats()
    return success(data=stats)

@router.get("/internal/users/active", dependencies=[Depends(verify_internal_key)])
async def get_active_users_internal():
    users = await AuthRepository.list_active_users()
    return success(data=users)

@router.get("/internal/users/{user_id}", dependencies=[Depends(verify_internal_key)])
async def get_user_internal(user_id: str):
    user = await AuthRepository.get_user_by_id(user_id)
    if not user:
        raise AppError("USER_NOT_FOUND", "Không tìm thấy người dùng", status_code=404)
    return success(data=user)


@router.post("/internal/cleanup-expired", dependencies=[Depends(verify_internal_key)])
async def cleanup_expired_auth_records_internal():
    cleaned = await AuthRepository.cleanup_expired_records()
    return success(data=cleaned, message="Đã dọn dẹp bản ghi OTP và phiên hết hạn")
