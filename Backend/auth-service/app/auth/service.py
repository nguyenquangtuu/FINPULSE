import asyncio
import logging
from typing import Optional
import httpx
from app.auth.repository import AuthRepository
from app.core.security import generate_otp, create_access_token, create_refresh_token, decode_token
from app.core.email import send_otp_email, send_welcome_email
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("auth-service.service")

_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(8.0, connect=3.0),
            limits=httpx.Limits(max_connections=60, max_keepalive_connections=20, keepalive_expiry=60.0),
        )
    return _http_client


async def close_http_client():
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


class AuthService:
    @staticmethod
    async def bootstrap_new_user_resources(user_id: str, role: str = "USER"):
        """Provision starter cash wallet and default notification preferences with retry resilience."""
        if role != "USER":
            return
        sys_settings = await AuthRepository.get_system_settings()
        headers = {"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY}
        client = get_http_client()

        async def init_wallet():
            for attempt in range(3):
                try:
                    r = await client.post(
                        f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/users/{user_id}/init-default-wallet",
                        headers=headers,
                        timeout=4.0,
                    )
                    if r.status_code == 200:
                        return
                except Exception as e:
                    if attempt == 2:
                        logger.warning(f"Could not init default wallet for {user_id}: {e}")
                await asyncio.sleep(0.3 * (attempt + 1))

        async def init_prefs():
            for attempt in range(3):
                try:
                    r = await client.post(
                        f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/preferences/{user_id}/init",
                        json={
                            "alert_threshold": sys_settings["default_alert_threshold"],
                            "daily_reminder_time": sys_settings["default_reminder_time"],
                        },
                        headers=headers,
                        timeout=4.0,
                    )
                    if r.status_code == 200:
                        return
                except Exception as e:
                    if attempt == 2:
                        logger.warning(f"Could not init notification prefs for {user_id}: {e}")
                await asyncio.sleep(0.3 * (attempt + 1))

        await asyncio.gather(init_wallet(), init_prefs())

    @staticmethod
    async def admin_provision_user(full_name: str, email: str, role: str = "USER") -> dict:
        existing = await AuthRepository.get_user_by_email(email)
        if existing:
            raise AppError("EMAIL_EXISTS", "Email này đã tồn tại trên hệ thống", status_code=400)
        created = await AuthRepository.create_user(
            full_name=full_name.strip(),
            email=email,
            role=role,
        )
        await AuthService.bootstrap_new_user_resources(created["user_id"], created["role"])
        await send_welcome_email(created["email"], created["full_name"], created["role"])
        return created

    @staticmethod
    async def request_register(email: str, full_name: str) -> dict:
        sys_settings = await AuthRepository.get_system_settings()
        if not sys_settings.get("allow_registration", True):
            raise AppError(
                "REGISTRATION_CLOSED",
                "Hệ thống hiện đang tạm đóng đăng ký tài khoản mới",
                status_code=403,
            )

        existing_user = await AuthRepository.get_user_by_email(email)
        if existing_user:
            raise AppError("EMAIL_EXISTS", "Email đã tồn tại trên hệ thống, vui lòng chọn đăng nhập", status_code=400)

        otp_code = generate_otp()
        await AuthRepository.save_otp(email, otp_code, "REGISTER", full_name)
        await send_otp_email(email, otp_code, "REGISTER")
        return {"message": "Mã OTP kích hoạt đã được gửi tới email của bạn", "email": email}

    @staticmethod
    async def request_login(email: str) -> dict:
        user = await AuthRepository.get_user_by_email(email)
        if not user:
            raise AppError("USER_NOT_FOUND", "Email chưa được đăng ký trong hệ thống", status_code=404)
        if user["status"] == "LOCKED":
            raise AppError("ACCOUNT_LOCKED", "Tài khoản của bạn đã bị khóa tạm thời", status_code=403)
        if user["status"] == "INACTIVE":
            raise AppError("ACCOUNT_INACTIVE", "Tài khoản chưa được kích hoạt", status_code=403)

        otp_code = generate_otp()
        await AuthRepository.save_otp(email, otp_code, "LOGIN")
        await send_otp_email(email, otp_code, "LOGIN")
        return {"message": "Mã OTP đăng nhập đã được gửi tới email của bạn", "email": email}

    @staticmethod
    async def verify_otp(email: str, otp_code: str, device_info: str = "Web", ip_address: str = "127.0.0.1") -> dict:
        outcome, user = await AuthRepository.verify_and_consume_otp_atomic(email, otp_code)
        if outcome == "OTP_EXPIRED":
            raise AppError("OTP_EXPIRED", "Mã OTP không hợp lệ hoặc đã hết hạn", status_code=400)
        if outcome == "OTP_MAX_ATTEMPTS":
            raise AppError("OTP_MAX_ATTEMPTS", "Bạn đã nhập sai quá số lần cho phép. Vui lòng yêu cầu mã mới", status_code=400)
        if outcome == "OTP_INVALID":
            raise AppError("OTP_INVALID", "Mã OTP không chính xác", status_code=400)
        if outcome == "REGISTRATION_CLOSED":
            raise AppError("REGISTRATION_CLOSED", "Hệ thống hiện đang tạm đóng đăng ký tài khoản mới", status_code=403)
        if outcome == "ACCOUNT_NOT_ACTIVE" or not user or user["status"] != "ACTIVE":
            raise AppError("ACCOUNT_NOT_ACTIVE", "Tài khoản không ở trạng thái hoạt động", status_code=403)

        if outcome == "REGISTERED":
            await AuthService.bootstrap_new_user_resources(user["user_id"], user["role"])

        refresh_token = create_refresh_token(user["user_id"])
        session_id = await AuthRepository.create_session(user["user_id"], refresh_token, device_info, ip_address)
        access_token = create_access_token(user["user_id"], user["email"], user["role"], session_id=session_id)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "user": user,
        }

    @staticmethod
    async def refresh_access_token(refresh_token: str, rotate: bool = True) -> dict:
        if not refresh_token:
            raise AppError("INVALID_TOKEN", "Yêu cầu refresh token hợp lệ", status_code=401)
        claims = decode_token(refresh_token)
        if claims.get("type") != "refresh":
            raise AppError("INVALID_TOKEN", "Yêu cầu refresh token hợp lệ", status_code=401)

        session = await AuthRepository.get_session_by_token(refresh_token)
        if not session:
            raise AppError("SESSION_REVOKED", "Phiên đăng nhập đã bị thu hồi hoặc hết hạn", status_code=401)

        user = await AuthRepository.get_user_by_id(session["user_id"])
        if not user or user["status"] != "ACTIVE":
            raise AppError("USER_UNAVAILABLE", "Người dùng không khả dụng", status_code=403)

        next_refresh_token = refresh_token
        if rotate:
            candidate_refresh = create_refresh_token(user["user_id"])
            rotated = await AuthRepository.rotate_session_refresh_token(
                session["session_id"], refresh_token, candidate_refresh
            )
            if rotated:
                next_refresh_token = candidate_refresh

        new_access_token = create_access_token(
            user["user_id"], user["email"], user["role"], session_id=session["session_id"]
        )
        return {
            "access_token": new_access_token,
            "refresh_token": next_refresh_token,
            "token_type": "Bearer",
        }

    @staticmethod
    async def delete_user_distributed(target_user_id: str) -> dict:
        target = await AuthRepository.get_user_by_id(target_user_id)
        if not target:
            raise AppError("USER_NOT_FOUND", "Không tìm thấy tài khoản người dùng", status_code=404)

        previous_status = target.get("status", "ACTIVE")
        headers = {"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY}
        client = get_http_client()

        # Pre-flight health check on all downstream services BEFORE any destructive purge (Saga safety guard)
        health_targets = [
            ("finance-core-service", f"{settings.FINANCE_SERVICE_URL}/health"),
            ("category-service", f"{settings.CATEGORY_SERVICE_URL}/health"),
            ("attachment-service", f"{settings.ATTACHMENT_SERVICE_URL}/health"),
            ("notification-service", f"{settings.NOTIFICATION_SERVICE_URL}/health"),
            ("integration-service", f"{settings.INTEGRATION_SERVICE_URL}/health"),
        ]

        async def _probe(svc_name: str, url: str) -> Optional[str]:
            try:
                r = await client.get(url, timeout=2.5)
                if r.status_code == 200:
                    return None
            except Exception:
                pass
            return svc_name

        unhealthy = [x for x in await asyncio.gather(*(_probe(n, u) for n, u in health_targets)) if x]
        if unhealthy:
            raise AppError(
                "DOWNSTREAM_UNAVAILABLE",
                f"Không thể xóa tài khoản lúc này do dịch vụ liên quan tạm gián đoạn ({', '.join(unhealthy)}). Dữ liệu người dùng vẫn được giữ nguyên an toàn.",
                status_code=503,
            )

        # Step 1: Lock account & revoke sessions immediately so access stops before downstream purge
        await AuthRepository.update_user_status_atomic(target_user_id, "LOCKED")

        cleanup_targets = [
            ("finance-core-service", f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/users/{target_user_id}"),
            ("category-service", f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/users/{target_user_id}"),
            ("attachment-service", f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/users/{target_user_id}"),
            ("notification-service", f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/users/{target_user_id}"),
            ("integration-service", f"{settings.INTEGRATION_SERVICE_URL}/api/integrations/internal/users/{target_user_id}"),
        ]

        async def purge(svc_name: str, url: str) -> Optional[str]:
            for attempt in range(3):
                try:
                    resp = await client.delete(url, headers=headers, timeout=8.0)
                    if resp.status_code == 200:
                        return None
                    logger.warning(f"Purge returned {resp.status_code} from {svc_name} (attempt {attempt + 1})")
                except Exception as e:
                    logger.warning(f"Purge connection failed for {svc_name} (attempt {attempt + 1}): {e}")
                if attempt < 2:
                    await asyncio.sleep(0.4 * (attempt + 1))
            return svc_name

        results = await asyncio.gather(*(purge(name, u) for name, u in cleanup_targets))
        failed_services = [name for name in results if name is not None]

        if failed_services:
            if len(failed_services) == len(cleanup_targets) and previous_status != "LOCKED":
                await AuthRepository.update_user_status_atomic(target_user_id, previous_status)
            raise AppError(
                "DISTRIBUTED_PURGE_INCOMPLETE",
                f"Tài khoản đã được khóa an toàn nhưng chưa hoàn tất thu dọn tại: {', '.join(failed_services)}. Vui lòng thử xóa lại.",
                status_code=503,
            )

        await AuthRepository.delete_user_hard(target_user_id, email=target.get("email"))
        return target
