import time
import uuid
import json
from typing import Optional, List, Dict, Any
import aiomysql
import httpx
from app.core.database import db_pool
from app.core.config import settings

_sys_defaults_cache: tuple[float, Dict[str, Any]] | None = None

class NotificationRepository:
    @staticmethod
    async def create(user_id: str, notif_type: str, title: str, content: str, data: Optional[dict] = None) -> Dict[str, Any]:
        notification_id = str(uuid.uuid4())
        data_json = json.dumps(data, ensure_ascii=False) if data else None
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO notifications (notification_id, user_id, type, title, content, data, is_read)
                    VALUES (%s, %s, %s, %s, %s, %s, FALSE)
                    """,
                    (notification_id, user_id, notif_type, title, content, data_json),
                )
        return await NotificationRepository.get_by_id(notification_id)

    @staticmethod
    async def get_by_id(notification_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM notifications WHERE notification_id = %s", (notification_id,))
                row = await cur.fetchone()
                if row and isinstance(row.get("data"), str):
                    try:
                        row["data"] = json.loads(row["data"])
                    except Exception:
                        pass
                return row

    @staticmethod
    async def list_for_user(user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT %s",
                    (user_id, limit),
                )
                rows = await cur.fetchall()
                for r in rows:
                    if r.get("data") and isinstance(r["data"], str):
                        try:
                            r["data"] = json.loads(r["data"])
                        except Exception:
                            pass
                return rows

    @staticmethod
    async def mark_as_read(notification_id: str, user_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE notifications SET is_read = TRUE WHERE notification_id = %s AND user_id = %s",
                    (notification_id, user_id),
                )

    @staticmethod
    async def mark_all_as_read(user_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE notifications SET is_read = TRUE WHERE user_id = %s",
                    (user_id,),
                )

    @staticmethod
    async def delete(notification_id: str, user_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "DELETE FROM notifications WHERE notification_id = %s AND user_id = %s",
                    (notification_id, user_id),
                )

    @staticmethod
    async def fetch_system_default_prefs() -> Dict[str, Any]:
        global _sys_defaults_cache
        now = time.monotonic()
        if _sys_defaults_cache is not None and (now - _sys_defaults_cache[0]) < 4.0:
            return _sys_defaults_cache[1]
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                resp = await client.get(
                    f"{settings.AUTH_SERVICE_URL}/api/auth/internal/settings",
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
                if resp.status_code == 200:
                    data = resp.json().get("data") or {}
                    defaults = {
                        "alert_threshold": int(data.get("default_alert_threshold", 80)),
                        "daily_reminder_time": str(data.get("default_reminder_time", "20:00") or "20:00"),
                    }
                    _sys_defaults_cache = (now, defaults)
                    return defaults
        except Exception:
            pass
        return {"alert_threshold": 80, "daily_reminder_time": "20:00"}

    @staticmethod
    async def init_default_preferences(
        user_id: str,
        alert_threshold: Optional[int] = None,
        daily_reminder_time: Optional[str] = None,
    ) -> Dict[str, Any]:
        sys_def = await NotificationRepository.fetch_system_default_prefs()
        th = alert_threshold if alert_threshold is not None else sys_def["alert_threshold"]
        rt = daily_reminder_time or sys_def["daily_reminder_time"]
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT IGNORE INTO notification_preferences (
                        user_id, email_alerts_enabled, alert_threshold, daily_reminder_enabled, daily_reminder_time
                    ) VALUES (%s, TRUE, %s, TRUE, %s)
                    """,
                    (user_id, th, rt),
                )
        return await NotificationRepository.get_preferences(user_id)

    @staticmethod
    async def get_preferences(user_id: str) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM notification_preferences WHERE user_id = %s", (user_id,))
                row = await cur.fetchone()
        if not row:
            sys_def = await NotificationRepository.fetch_system_default_prefs()
            async with db_pool.acquire() as conn:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        INSERT IGNORE INTO notification_preferences (
                            user_id, email_alerts_enabled, alert_threshold, daily_reminder_enabled, daily_reminder_time
                        ) VALUES (%s, TRUE, %s, TRUE, %s)
                        """,
                        (user_id, sys_def["alert_threshold"], sys_def["daily_reminder_time"]),
                    )
                    await cur.execute("SELECT * FROM notification_preferences WHERE user_id = %s", (user_id,))
                    row = await cur.fetchone()
        if row:
            row["email_alerts_enabled"] = bool(row.get("email_alerts_enabled", True))
            row["daily_reminder_enabled"] = bool(row.get("daily_reminder_enabled", True))
            return row
        return {
            "user_id": user_id,
            "email_alerts_enabled": True,
            "alert_threshold": 80,
            "daily_reminder_enabled": True,
            "daily_reminder_time": "20:00",
        }

    @staticmethod
    async def has_reminder_sent_today(user_id: str) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT 1 FROM notifications
                    WHERE user_id = %s
                      AND type = 'REMINDER'
                      AND title LIKE 'Nhắc nhở ghi sổ%%'
                      AND DATE(created_at) = CURDATE()
                    LIMIT 1
                    """,
                    (user_id,),
                )
                return (await cur.fetchone()) is not None

    @staticmethod
    async def update_preferences(user_id: str, payload: dict) -> Dict[str, Any]:
        current = await NotificationRepository.get_preferences(user_id)
        merged = {
            "email_alerts_enabled": payload.get("email_alerts_enabled", current.get("email_alerts_enabled", True)),
            "alert_threshold": payload.get("alert_threshold", current.get("alert_threshold", 80)),
            "daily_reminder_enabled": payload.get("daily_reminder_enabled", current.get("daily_reminder_enabled", True)),
            "daily_reminder_time": payload.get("daily_reminder_time", current.get("daily_reminder_time", "20:00")),
        }
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO notification_preferences (user_id, email_alerts_enabled, alert_threshold, daily_reminder_enabled, daily_reminder_time)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        email_alerts_enabled = VALUES(email_alerts_enabled),
                        alert_threshold = VALUES(alert_threshold),
                        daily_reminder_enabled = VALUES(daily_reminder_enabled),
                        daily_reminder_time = VALUES(daily_reminder_time)
                    """,
                    (
                        user_id,
                        merged["email_alerts_enabled"],
                        merged["alert_threshold"],
                        merged["daily_reminder_enabled"],
                        merged["daily_reminder_time"],
                    ),
                )
        return await NotificationRepository.get_preferences(user_id)

    @staticmethod
    async def list_due_reminder_users(current_hhmm: str) -> List[str]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT user_id FROM notification_preferences
                    WHERE daily_reminder_enabled = TRUE AND daily_reminder_time = %s
                    """,
                    (current_hhmm,),
                )
                rows = await cur.fetchall()
                return [r["user_id"] for r in rows]

    @staticmethod
    async def list_system_broadcast_history(limit: int = 30) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT notification_id, title, content, data, created_at
                    FROM notifications
                    WHERE type = 'SYSTEM' AND data IS NOT NULL
                    ORDER BY created_at DESC
                    LIMIT 300
                    """
                )
                rows = await cur.fetchall()

        seen_batches = set()
        history: List[Dict[str, Any]] = []
        for r in rows:
            meta = r.get("data")
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except Exception:
                    meta = None
            if not isinstance(meta, dict) or not meta.get("broadcast_id"):
                continue
            bid = meta["broadcast_id"]
            if bid in seen_batches:
                continue
            seen_batches.add(bid)
            history.append({
                "broadcast_id": bid,
                "title": r["title"],
                "content": r["content"],
                "recipient_count": meta.get("recipient_count", 0),
                "send_email": bool(meta.get("send_email", False)),
                "sent_by_email": meta.get("sent_by_email", ""),
                "created_at": r["created_at"],
            })
            if len(history) >= limit:
                break
        return history

    @staticmethod
    async def delete_system_broadcast(broadcast_id: str) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT title FROM notifications
                        WHERE type = 'SYSTEM' AND JSON_UNQUOTE(JSON_EXTRACT(data, '$.broadcast_id')) = %s
                        LIMIT 1
                        """,
                        (broadcast_id,),
                    )
                    sample = await cur.fetchone()
                    if not sample:
                        await conn.rollback()
                        return {"deleted_count": 0, "title": None}

                    await cur.execute(
                        """
                        DELETE FROM notifications
                        WHERE type = 'SYSTEM' AND JSON_UNQUOTE(JSON_EXTRACT(data, '$.broadcast_id')) = %s
                        """,
                        (broadcast_id,),
                    )
                    deleted_count = cur.rowcount
                await conn.commit()
                return {"deleted_count": deleted_count, "title": sample["title"]}
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def purge_user_data(user_id: str) -> Dict[str, int]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute("DELETE FROM notifications WHERE user_id = %s", (user_id,))
                    n_del = cur.rowcount
                    await cur.execute("DELETE FROM notification_preferences WHERE user_id = %s", (user_id,))
                    p_del = cur.rowcount
                await conn.commit()
                return {"notifications": n_del, "preferences": p_del}
            except Exception as e:
                await conn.rollback()
                raise e
