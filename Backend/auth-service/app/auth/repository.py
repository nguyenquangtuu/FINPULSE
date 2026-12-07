import uuid
import hashlib
import hmac
import datetime
from typing import Optional, Dict, Any, List, Tuple
import aiomysql
from app.core.database import db_pool
from app.core.config import settings
from app.core.cache import mark_session_revoked, invalidate_user_access_cache
from app.core.security import hash_otp
from app.core.errors import AppError

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))


def _vn_now() -> datetime.datetime:
    return datetime.datetime.now(VN_TZ).replace(tzinfo=None)

class AuthRepository:
    @staticmethod
    async def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM users WHERE email = %s", (email,))
                return await cur.fetchone()

    @staticmethod
    async def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
                return await cur.fetchone()

    @staticmethod
    async def list_active_users() -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT user_id, email, full_name, role FROM users WHERE status = 'ACTIVE'")
                return await cur.fetchall()

    @staticmethod
    async def create_user(full_name: str, email: str, role: str = "USER") -> Dict[str, Any]:
        user_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    INSERT INTO users (user_id, full_name, email, status, role, currency)
                    VALUES (%s, %s, %s, 'ACTIVE', %s, 'VND')
                    """,
                    (user_id, full_name, email, role),
                )
                return await AuthRepository.get_user_by_id(user_id)

    @staticmethod
    async def update_user(user_id: str, full_name: Optional[str], currency: Optional[str], avatar_url: Optional[str]) -> Optional[Dict[str, Any]]:
        updates = []
        params = []
        if full_name is not None:
            updates.append("full_name = %s")
            params.append(full_name)
        if currency is not None:
            updates.append("currency = %s")
            params.append(currency)
        if avatar_url is not None:
            updates.append("avatar_url = %s")
            params.append(avatar_url)
        if not updates:
            return await AuthRepository.get_user_by_id(user_id)
        
        params.append(user_id)
        sql = f"UPDATE users SET {', '.join(updates)} WHERE user_id = %s"
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(sql, tuple(params))
        return await AuthRepository.get_user_by_id(user_id)

    @staticmethod
    async def save_otp(email: str, otp_code: str, otp_type: str, full_name: Optional[str] = None) -> str:
        otp_id = str(uuid.uuid4())
        clean_email = email.strip().lower()
        otp_digest = hash_otp(clean_email, otp_code)
        expires_at = _vn_now() + datetime.timedelta(minutes=5)
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # Rate-limit OTP generation per email (max 5 requests per 5 minutes to defeat infinite OTP reset brute-force & mail flooding)
                    await cur.execute(
                        """
                        SELECT COUNT(*) AS recent_cnt
                        FROM email_otps
                        WHERE email = %s AND created_at >= DATE_SUB(NOW(), INTERVAL 5 MINUTE)
                        """,
                        (clean_email,),
                    )
                    row = await cur.fetchone() or {}
                    if int(row.get("recent_cnt", 0)) >= 5:
                        await conn.rollback()
                        raise AppError(
                            "OTP_RATE_LIMITED",
                            "Bạn đã yêu cầu gửi mã OTP quá nhiều lần. Vui lòng đợi 5 phút rồi thử lại",
                            status_code=429,
                        )

                    # Invalidate previous unused OTPs for this email (OWASP single-active-OTP rule)
                    await cur.execute(
                        "UPDATE email_otps SET is_used = TRUE WHERE email = %s AND is_used = FALSE",
                        (clean_email,),
                    )
                    await cur.execute(
                        """
                        INSERT INTO email_otps (otp_id, email, otp_code, otp_type, full_name, attempts, is_used, expires_at)
                        VALUES (%s, %s, %s, %s, %s, 0, FALSE, %s)
                        """,
                        (otp_id, clean_email, otp_digest, otp_type, full_name, expires_at),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return otp_id

    @staticmethod
    async def verify_and_consume_otp_atomic(
        email: str,
        otp_code: str,
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Atomically verify HMAC-hashed OTP, enforce max-3-attempts brute-force protection, consume OTP once,
        and provision user if registering — all under InnoDB row-level X-lock (FOR UPDATE).
        Eliminates TOCTOU attempt bypass, concurrent OTP replay, and duplicate registration races.
        """
        clean_email = email.strip().lower()
        candidate_digest = hash_otp(clean_email, otp_code)
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT * FROM email_otps
                        WHERE email = %s AND is_used = FALSE AND expires_at > NOW()
                        ORDER BY created_at DESC LIMIT 1
                        FOR UPDATE
                        """,
                        (clean_email,),
                    )
                    otp_record = await cur.fetchone()
                    if not otp_record:
                        await conn.rollback()
                        return "OTP_EXPIRED", None

                    if otp_record["attempts"] >= 3:
                        await conn.rollback()
                        return "OTP_MAX_ATTEMPTS", None

                    stored_code = str(otp_record["otp_code"])
                    is_match = (
                        hmac.compare_digest(stored_code, candidate_digest)
                        if len(stored_code) == 64
                        else hmac.compare_digest(stored_code, otp_code.strip())
                    )
                    if not is_match:
                        await cur.execute(
                            "UPDATE email_otps SET attempts = attempts + 1 WHERE otp_id = %s",
                            (otp_record["otp_id"],),
                        )
                        await conn.commit()
                        return "OTP_INVALID", None

                    # Valid OTP -> consume atomically
                    await cur.execute(
                        "UPDATE email_otps SET is_used = TRUE WHERE email = %s AND is_used = FALSE",
                        (clean_email,),
                    )

                    await cur.execute(
                        "SELECT * FROM users WHERE email = %s FOR UPDATE",
                        (clean_email,),
                    )
                    user = await cur.fetchone()
                    if not user:
                        await cur.execute(
                            "SELECT setting_value FROM system_settings WHERE setting_key = 'allow_registration'"
                        )
                        reg_row = await cur.fetchone()
                        allow_reg = str((reg_row or {}).get("setting_value", "true")).lower() == "true"
                        if not allow_reg:
                            await conn.rollback()
                            return "REGISTRATION_CLOSED", None

                        new_uid = str(uuid.uuid4())
                        full_name = otp_record.get("full_name") or "User"
                        await cur.execute(
                            """
                            INSERT INTO users (user_id, full_name, email, status, role, currency, last_login_at)
                            VALUES (%s, %s, %s, 'ACTIVE', 'USER', 'VND', NOW())
                            """,
                            (new_uid, full_name, clean_email),
                        )
                        await cur.execute("SELECT * FROM users WHERE user_id = %s", (new_uid,))
                        user = await cur.fetchone()
                        await conn.commit()
                        return "REGISTERED", user
                    else:
                        if user["status"] != "ACTIVE":
                            await conn.commit()
                            return "ACCOUNT_NOT_ACTIVE", user
                        await cur.execute(
                            "UPDATE users SET last_login_at = NOW() WHERE user_id = %s",
                            (user["user_id"],),
                        )
                        await cur.execute("SELECT * FROM users WHERE user_id = %s", (user["user_id"],))
                        user = await cur.fetchone()

                await conn.commit()
                return "OK", user
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def create_session(user_id: str, refresh_token: str, device_info: Optional[str], ip_address: Optional[str]) -> str:
        session_id = str(uuid.uuid4())
        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        expires_at = _vn_now() + datetime.timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS)
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO sessions (session_id, user_id, refresh_token_hash, device_info, ip_address, status, expires_at)
                    VALUES (%s, %s, %s, %s, %s, 'ACTIVE', %s)
                    """,
                    (session_id, user_id, token_hash, device_info, ip_address, expires_at),
                )
        return session_id

    @staticmethod
    async def get_session_by_token(refresh_token: str) -> Optional[Dict[str, Any]]:
        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM sessions WHERE refresh_token_hash = %s AND status = 'ACTIVE' AND expires_at > NOW()",
                    (token_hash,),
                )
                return await cur.fetchone()

    @staticmethod
    async def rotate_session_refresh_token(session_id: str, old_refresh_token: str, new_refresh_token: str) -> Optional[Dict[str, Any]]:
        old_hash = hashlib.sha256(old_refresh_token.encode("utf-8")).hexdigest()
        new_hash = hashlib.sha256(new_refresh_token.encode("utf-8")).hexdigest()
        new_expires = _vn_now() + datetime.timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS)
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT * FROM sessions
                        WHERE session_id = %s AND refresh_token_hash = %s AND status = 'ACTIVE' AND expires_at > NOW()
                        FOR UPDATE
                        """,
                        (session_id, old_hash),
                    )
                    session = await cur.fetchone()
                    if not session:
                        await conn.rollback()
                        return None
                    await cur.execute(
                        "UPDATE sessions SET refresh_token_hash = %s, expires_at = %s WHERE session_id = %s",
                        (new_hash, new_expires, session_id),
                    )
                await conn.commit()
                return session
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def cleanup_expired_records() -> Dict[str, int]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "DELETE FROM email_otps WHERE expires_at < DATE_SUB(NOW(), INTERVAL 1 DAY) OR (is_used = TRUE AND created_at < DATE_SUB(NOW(), INTERVAL 1 DAY))"
                    )
                    otps_deleted = cur.rowcount
                    await cur.execute(
                        "DELETE FROM sessions WHERE expires_at < DATE_SUB(NOW(), INTERVAL 7 DAY) OR (status = 'REVOKED' AND created_at < DATE_SUB(NOW(), INTERVAL 7 DAY))"
                    )
                    sessions_deleted = cur.rowcount
                await conn.commit()
                return {"expired_otps_deleted": otps_deleted, "expired_sessions_deleted": sessions_deleted}
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def revoke_session(session_id: str, user_id: str) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE sessions SET status = 'REVOKED' WHERE session_id = %s AND user_id = %s",
                    (session_id, user_id),
                )
                revoked = cur.rowcount > 0
        if revoked:
            await mark_session_revoked(session_id, user_id=user_id)
        return revoked

    @staticmethod
    async def revoke_session_by_token(refresh_token: str) -> bool:
        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        revoked_row = None
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT session_id, user_id FROM sessions WHERE refresh_token_hash = %s AND status = 'ACTIVE' LIMIT 1",
                    (token_hash,),
                )
                revoked_row = await cur.fetchone()
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE sessions SET status = 'REVOKED' WHERE refresh_token_hash = %s AND status = 'ACTIVE'",
                    (token_hash,),
                )
                revoked = cur.rowcount > 0
        if revoked and revoked_row:
            await mark_session_revoked(revoked_row["session_id"], user_id=revoked_row["user_id"])
        return revoked

    @staticmethod
    async def list_active_sessions(
        user_id: str,
        current_refresh_token: Optional[str] = None,
        current_session_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        current_hash = (
            hashlib.sha256(current_refresh_token.encode("utf-8")).hexdigest()
            if current_refresh_token
            else None
        )
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT session_id, refresh_token_hash, device_info, ip_address, status, created_at, expires_at 
                    FROM sessions WHERE user_id = %s AND status = 'ACTIVE' AND expires_at > NOW()
                    ORDER BY created_at DESC
                    """,
                    (user_id,),
                )
                rows = await cur.fetchall()
                for r in rows:
                    by_sid = bool(current_session_id and r.get("session_id") == current_session_id)
                    by_hash = bool(current_hash and r.get("refresh_token_hash") == current_hash)
                    r["is_current"] = by_sid or by_hash
                    r.pop("refresh_token_hash", None)
                return rows

    @staticmethod
    async def list_users_for_admin(
        keyword: Optional[str] = None,
        role: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Dict[str, Any]:
        where_clauses = ["1=1"]
        params: List[Any] = []
        if keyword:
            where_clauses.append("(u.email LIKE %s OR u.full_name LIKE %s)")
            params.extend([f"%{keyword}%", f"%{keyword}%"])
        if role:
            where_clauses.append("u.role = %s")
            params.append(role)
        if status:
            where_clauses.append("u.status = %s")
            params.append(status)

        where_sql = " AND ".join(where_clauses)
        offset = (page - 1) * limit

        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(f"SELECT COUNT(*) FROM users u WHERE {where_sql}", tuple(params))
                total = (await cur.fetchone())[0]

            async with conn.cursor(aiomysql.DictCursor) as cur:
                sql = f"""
                    SELECT
                        u.user_id,
                        u.full_name,
                        u.email,
                        u.role,
                        u.status,
                        u.currency,
                        u.last_login_at,
                        u.created_at,
                        u.updated_at,
                        (
                            SELECT COUNT(*) FROM sessions s
                            WHERE s.user_id = u.user_id AND s.status = 'ACTIVE' AND s.expires_at > NOW()
                        ) AS active_sessions
                    FROM users u
                    WHERE {where_sql}
                    ORDER BY u.role DESC, u.created_at DESC
                    LIMIT %s OFFSET %s
                """
                await cur.execute(sql, tuple(params + [limit, offset]))
                items = await cur.fetchall()

        return {"items": items, "total": total, "page": page, "limit": limit}

    @staticmethod
    async def update_user_status_atomic(target_user_id: str, new_status: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute("SELECT * FROM users WHERE user_id = %s FOR UPDATE", (target_user_id,))
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        return None
                    await cur.execute(
                        "UPDATE users SET status = %s WHERE user_id = %s",
                        (new_status, target_user_id),
                    )
                    if new_status == "LOCKED":
                        await cur.execute(
                            "UPDATE sessions SET status = 'REVOKED' WHERE user_id = %s AND status = 'ACTIVE'",
                            (target_user_id,),
                        )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        await invalidate_user_access_cache(target_user_id)
        return await AuthRepository.get_user_by_id(target_user_id)

    @staticmethod
    async def revoke_all_user_sessions(target_user_id: str) -> int:
        session_ids: List[str] = []
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT session_id FROM sessions WHERE user_id = %s AND status = 'ACTIVE'",
                    (target_user_id,),
                )
                session_ids = [r["session_id"] for r in await cur.fetchall()]
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE sessions SET status = 'REVOKED' WHERE user_id = %s AND status = 'ACTIVE'",
                    (target_user_id,),
                )
                count = cur.rowcount
        for sid in session_ids:
            await mark_session_revoked(sid, user_id=target_user_id)
        await invalidate_user_access_cache(target_user_id)
        return count

    @staticmethod
    async def touch_last_login(user_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("UPDATE users SET last_login_at = NOW() WHERE user_id = %s", (user_id,))

    @staticmethod
    async def check_access_state(user_id: str, session_id: Optional[str] = None) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT status, role FROM users WHERE user_id = %s", (user_id,))
                u = await cur.fetchone()
                if not u:
                    return {"valid": False, "code": "USER_NOT_FOUND", "message": "Tài khoản không còn tồn tại"}
                if u["status"] != "ACTIVE":
                    return {"valid": False, "code": "ACCOUNT_LOCKED", "message": "Tài khoản đã bị khóa"}
                if session_id:
                    await cur.execute(
                        "SELECT status FROM sessions WHERE session_id = %s AND user_id = %s AND expires_at > NOW()",
                        (session_id, user_id),
                    )
                    s = await cur.fetchone()
                    if not s or s["status"] != "ACTIVE":
                        return {"valid": False, "code": "SESSION_REVOKED", "message": "Phiên đăng nhập đã bị thu hồi"}
                return {"valid": True, "code": "OK", "role": u["role"]}

    @staticmethod
    async def update_user_role_atomic(target_user_id: str, new_role: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute("SELECT * FROM users WHERE user_id = %s FOR UPDATE", (target_user_id,))
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        return None
                    await cur.execute(
                        "UPDATE users SET role = %s WHERE user_id = %s",
                        (new_role, target_user_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        await invalidate_user_access_cache(target_user_id)
        return await AuthRepository.get_user_by_id(target_user_id)

    @staticmethod
    async def update_user_email_atomic(target_user_id: str, new_email: str) -> Optional[tuple[str, Dict[str, Any]]]:
        clean_email = new_email.strip().lower()
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute("SELECT * FROM users WHERE user_id = %s FOR UPDATE", (target_user_id,))
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        return None

                    old_email = existing["email"]
                    if old_email.lower() != clean_email:
                        await cur.execute(
                            "SELECT user_id FROM users WHERE email = %s AND user_id != %s",
                            (clean_email, target_user_id),
                        )
                        dup = await cur.fetchone()
                        if dup:
                            await conn.rollback()
                            raise ValueError("EMAIL_EXISTS")

                        await cur.execute("DELETE FROM email_otps WHERE email IN (%s, %s)", (old_email, clean_email))
                        await cur.execute(
                            "UPDATE users SET email = %s WHERE user_id = %s",
                            (clean_email, target_user_id),
                        )
                        await cur.execute(
                            "UPDATE sessions SET status = 'REVOKED' WHERE user_id = %s AND status = 'ACTIVE'",
                            (target_user_id,),
                        )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        updated = await AuthRepository.get_user_by_id(target_user_id)
        return (old_email, updated)

    @staticmethod
    async def delete_user_hard(target_user_id: str, email: Optional[str] = None) -> bool:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    if email:
                        await cur.execute("DELETE FROM email_otps WHERE email = %s", (email,))
                    await cur.execute("DELETE FROM users WHERE user_id = %s", (target_user_id,))
                    deleted = cur.rowcount > 0
                await conn.commit()
                return deleted
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def get_system_settings() -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT setting_key, setting_value FROM system_settings")
                rows = await cur.fetchall()
        kv = {r["setting_key"]: r["setting_value"] for r in rows}
        try:
            threshold = int(kv.get("default_alert_threshold", "80"))
            if threshold not in (50, 70, 80, 90, 100):
                threshold = 80
        except Exception:
            threshold = 80
        try:
            max_mb = max(1, min(20, int(kv.get("max_attachment_size_mb", "10"))))
        except Exception:
            max_mb = 10
        reminder_time = str(kv.get("default_reminder_time", "20:00") or "20:00")
        return {
            "allow_registration": str(kv.get("allow_registration", "true")).lower() == "true",
            "default_alert_threshold": threshold,
            "default_reminder_time": reminder_time,
            "max_attachment_size_mb": max_mb,
        }

    @staticmethod
    async def update_system_settings(
        updates: Optional[Dict[str, Any]] = None,
        admin_id: Optional[str] = None,
        allow_registration: Optional[bool] = None,
    ) -> Dict[str, Any]:
        merged = dict(updates or {})
        if allow_registration is not None and "allow_registration" not in merged:
            merged["allow_registration"] = allow_registration
        updates = merged
        serialized: List[tuple[str, str]] = []
        if "allow_registration" in updates and updates["allow_registration"] is not None:
            serialized.append(("allow_registration", "true" if updates["allow_registration"] else "false"))
        if "default_alert_threshold" in updates and updates["default_alert_threshold"] is not None:
            serialized.append(("default_alert_threshold", str(int(updates["default_alert_threshold"]))))
        if "default_reminder_time" in updates and updates["default_reminder_time"] is not None:
            serialized.append(("default_reminder_time", str(updates["default_reminder_time"])))
        if "max_attachment_size_mb" in updates and updates["max_attachment_size_mb"] is not None:
            serialized.append(("max_attachment_size_mb", str(int(updates["max_attachment_size_mb"]))))

        if serialized:
            async with db_pool.acquire() as conn:
                async with conn.cursor() as cur:
                    for key, val in serialized:
                        await cur.execute(
                            """
                            INSERT INTO system_settings (setting_key, setting_value, updated_by)
                            VALUES (%s, %s, %s)
                            ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value), updated_by = VALUES(updated_by)
                            """,
                            (key, val, admin_id),
                        )
        return await AuthRepository.get_system_settings()

    @staticmethod
    async def create_audit_log(
        admin_id: Optional[str],
        admin_email: str,
        action: str,
        target_type: str,
        target_label: Optional[str] = None,
        detail: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        log_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO admin_audit_logs (
                        log_id, admin_id, admin_email, action, target_type, target_label, detail, ip_address
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (log_id, admin_id, admin_email, action, target_type, target_label, detail, ip_address),
                )
        return {"log_id": log_id}

    @staticmethod
    async def list_audit_logs(
        target_type: Optional[str] = None,
        action: Optional[str] = None,
        keyword: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
        export_all: bool = False,
    ) -> Dict[str, Any]:
        where_clauses = ["1=1"]
        params: List[Any] = []
        if target_type:
            where_clauses.append("target_type = %s")
            params.append(target_type)
        if action:
            where_clauses.append("action = %s")
            params.append(action)
        if keyword:
            where_clauses.append("(admin_email LIKE %s OR target_label LIKE %s OR detail LIKE %s OR action LIKE %s)")
            params.extend([f"%{keyword}%"] * 4)
        if from_date:
            f_val = f"{from_date} 00:00:00" if len(from_date.strip()) == 10 else from_date.strip()
            where_clauses.append("created_at >= %s")
            params.append(f_val)
        if to_date:
            t_val = f"{to_date} 23:59:59" if len(to_date.strip()) == 10 else to_date.strip()
            where_clauses.append("created_at <= %s")
            params.append(t_val)

        where_sql = " AND ".join(where_clauses)
        effective_limit = 5000 if export_all else limit
        offset = 0 if export_all else (page - 1) * limit

        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(f"SELECT COUNT(*) FROM admin_audit_logs WHERE {where_sql}", tuple(params))
                total = (await cur.fetchone())[0]

            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    f"""
                    SELECT log_id, admin_id, admin_email, action, target_type, target_label, detail, ip_address, created_at
                    FROM admin_audit_logs
                    WHERE {where_sql}
                    ORDER BY created_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    tuple(params + [effective_limit, offset]),
                )
                items = await cur.fetchall()

        return {"items": items, "total": total, "page": page, "limit": effective_limit}

    @staticmethod
    async def get_platform_stats() -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT
                        COUNT(*) AS total_users,
                        COALESCE(SUM(CASE WHEN status = 'ACTIVE' THEN 1 ELSE 0 END), 0) AS active_users,
                        COALESCE(SUM(CASE WHEN status = 'LOCKED' THEN 1 ELSE 0 END), 0) AS locked_users,
                        COALESCE(SUM(CASE WHEN role = 'ADMIN' THEN 1 ELSE 0 END), 0) AS admin_users,
                        COALESCE(SUM(CASE WHEN created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY) THEN 1 ELSE 0 END), 0) AS new_users_7d
                    FROM users
                    """
                )
                u_stats = await cur.fetchone() or {}

                await cur.execute(
                    "SELECT COUNT(*) AS active_sessions FROM sessions WHERE status = 'ACTIVE' AND expires_at > NOW()"
                )
                s_stats = await cur.fetchone() or {}

                await cur.execute(
                    """
                    SELECT user_id, full_name, email, role, status, created_at
                    FROM users
                    ORDER BY created_at DESC
                    LIMIT 5
                    """
                )
                recent_rows = await cur.fetchall()
                recent_users = [
                    {
                        **r,
                        "created_at": r["created_at"].isoformat() if isinstance(r.get("created_at"), datetime.datetime) else str(r.get("created_at") or ""),
                    }
                    for r in recent_rows
                ]

                sys_settings = await AuthRepository.get_system_settings()

                return {
                    "total_users": int(u_stats.get("total_users", 0)),
                    "active_users": int(u_stats.get("active_users", 0)),
                    "locked_users": int(u_stats.get("locked_users", 0)),
                    "admin_users": int(u_stats.get("admin_users", 0)),
                    "new_users_7d": int(u_stats.get("new_users_7d", 0)),
                    "active_sessions": int(s_stats.get("active_sessions", 0)),
                    "allow_registration": sys_settings["allow_registration"],
                    "recent_users": recent_users,
                }
