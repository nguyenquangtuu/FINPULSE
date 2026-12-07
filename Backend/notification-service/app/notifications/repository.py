import datetime
import json
import time
import uuid
from typing import Optional, List, Dict, Any
import aiomysql
import httpx
from app.core.database import db_pool
from app.core.config import settings

_sys_defaults_cache: tuple[float, Dict[str, Any]] | None = None
_repo_http_client: httpx.AsyncClient | None = None
VN_TZ = datetime.timezone(datetime.timedelta(hours=7))


def get_http_client() -> httpx.AsyncClient:
    global _repo_http_client
    if _repo_http_client is None or _repo_http_client.is_closed:
        _repo_http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(4.0, connect=2.0),
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=15, keepalive_expiry=60.0),
        )
    return _repo_http_client


async def close_http_client():
    global _repo_http_client
    if _repo_http_client is not None and not _repo_http_client.is_closed:
        await _repo_http_client.aclose()
    _repo_http_client = None


def _vn_today() -> datetime.date:
    return datetime.datetime.now(VN_TZ).date()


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
    async def create_many_system_broadcast(
        broadcast_id: str,
        title: str,
        content: str,
        recipient_ids: List[str],
        send_email: bool,
        sent_by_email: str,
        recipient_emails: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        recipient_count = len(recipient_ids)
        batch_meta: Dict[str, Any] = {
            "broadcast_id": broadcast_id,
            "recipient_count": recipient_count,
            "send_email": send_email,
            "sent_by_email": sent_by_email,
            "target_scope": "TARGETED" if recipient_emails else "ALL",
        }
        if recipient_emails:
            batch_meta["recipient_emails"] = recipient_emails
        data_json = json.dumps(batch_meta, ensure_ascii=False)
        now_iso = datetime.datetime.now(VN_TZ).replace(tzinfo=None).isoformat()
        records: List[Dict[str, Any]] = []
        rows_to_insert = []
        for uid in recipient_ids:
            nid = str(uuid.uuid4())
            rows_to_insert.append((nid, uid, "SYSTEM", title, content, data_json, False))
            records.append(
                {
                    "notification_id": nid,
                    "user_id": uid,
                    "type": "SYSTEM",
                    "title": title,
                    "content": content,
                    "data": batch_meta,
                    "is_read": False,
                    "created_at": now_iso,
                }
            )

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        INSERT INTO system_broadcasts (broadcast_id, title, content, recipient_count, send_email, sent_by_email)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (broadcast_id, title, content, recipient_count, send_email, sent_by_email),
                    )
                    if rows_to_insert:
                        await cur.executemany(
                            """
                            INSERT INTO notifications (notification_id, user_id, type, title, content, data, is_read)
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """,
                            rows_to_insert,
                        )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return records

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
    async def mark_as_read(notification_id: str, user_id: str) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE notifications SET is_read = TRUE WHERE notification_id = %s AND user_id = %s",
                    (notification_id, user_id),
                )
                return cur.rowcount > 0

    @staticmethod
    async def mark_all_as_read(user_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE notifications SET is_read = TRUE WHERE user_id = %s",
                    (user_id,),
                )

    @staticmethod
    async def delete(notification_id: str, user_id: str) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "DELETE FROM notifications WHERE notification_id = %s AND user_id = %s",
                    (notification_id, user_id),
                )
                return cur.rowcount > 0

    @staticmethod
    async def fetch_system_default_prefs() -> Dict[str, Any]:
        global _sys_defaults_cache
        now = time.monotonic()
        if _sys_defaults_cache is not None and (now - _sys_defaults_cache[0]) < 4.0:
            return _sys_defaults_cache[1]
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/settings",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=2.0,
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
        if _sys_defaults_cache is not None:
            return _sys_defaults_cache[1]
        return {"alert_threshold": 80, "daily_reminder_time": "20:00"}

    @staticmethod
    async def get_preferences_map_for_users(user_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        if not user_ids:
            return {}
        fmt = ",".join(["%s"] * len(user_ids))
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    f"SELECT * FROM notification_preferences WHERE user_id IN ({fmt})",
                    tuple(user_ids),
                )
                rows = await cur.fetchall()
        return {
            r["user_id"]: {
                **r,
                "email_alerts_enabled": bool(r.get("email_alerts_enabled", True)),
                "daily_reminder_enabled": bool(r.get("daily_reminder_enabled", True)),
            }
            for r in rows
        }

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
    async def claim_reminder_for_today(user_id: str) -> bool:
        """Atomically mark today's reminder sent on notification_preferences using last_reminded_date (zero fragile string matching)."""
        today = _vn_today()
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE notification_preferences
                    SET last_reminded_date = %s
                    WHERE user_id = %s AND (last_reminded_date IS NULL OR last_reminded_date < %s)
                    """,
                    (today, user_id, today),
                )
                return cur.rowcount > 0

    @staticmethod
    async def update_preferences(user_id: str, payload: dict) -> Dict[str, Any]:
        current = await NotificationRepository.get_preferences(user_id)
        new_time = payload.get("daily_reminder_time", current.get("daily_reminder_time", "20:00"))
        reset_reminded = (
            "daily_reminder_time" in payload
            and payload["daily_reminder_time"]
            and payload["daily_reminder_time"] != current.get("daily_reminder_time")
        )
        merged = {
            "email_alerts_enabled": payload.get("email_alerts_enabled", current.get("email_alerts_enabled", True)),
            "alert_threshold": payload.get("alert_threshold", current.get("alert_threshold", 80)),
            "daily_reminder_enabled": payload.get("daily_reminder_enabled", current.get("daily_reminder_enabled", True)),
            "daily_reminder_time": new_time,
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
                        daily_reminder_time = VALUES(daily_reminder_time),
                        last_reminded_date = IF(%s, NULL, last_reminded_date)
                    """,
                    (
                        user_id,
                        merged["email_alerts_enabled"],
                        merged["alert_threshold"],
                        merged["daily_reminder_enabled"],
                        merged["daily_reminder_time"],
                        1 if reset_reminded else 0,
                    ),
                )
        return await NotificationRepository.get_preferences(user_id)

    @staticmethod
    async def list_due_reminder_users(current_hhmm: str) -> List[str]:
        """
        Match users whose daily_reminder_time <= current_hhmm (within a 30-minute catch-up window or exact match)
        and who haven't been reminded today yet, so a 1-minute scheduler jitter never drops a reminder.
        """
        today = _vn_today()
        hh, mm = map(int, current_hhmm.split(":"))
        cur_mins = hh * 60 + mm
        min_mins = max(0, cur_mins - 30)
        window_start = f"{min_mins // 60:02d}:{min_mins % 60:02d}"

        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT user_id FROM notification_preferences
                    WHERE daily_reminder_enabled = TRUE
                      AND daily_reminder_time >= %s
                      AND daily_reminder_time <= %s
                      AND (last_reminded_date IS NULL OR last_reminded_date < %s)
                    """,
                    (window_start, current_hhmm, today),
                )
                rows = await cur.fetchall()
                return [r["user_id"] for r in rows]

    @staticmethod
    async def list_system_broadcast_history(limit: int = 30) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT broadcast_id, title, content, recipient_count, send_email, sent_by_email, created_at
                    FROM system_broadcasts
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                table_rows = await cur.fetchall()
                if table_rows:
                    bids = [tr["broadcast_id"] for tr in table_rows if tr.get("broadcast_id")]
                    meta_by_bid: Dict[str, Dict[str, Any]] = {}
                    if bids:
                        placeholders = ",".join(["%s"] * len(bids))
                        await cur.execute(
                            f"""
                            SELECT JSON_UNQUOTE(JSON_EXTRACT(data, '$.broadcast_id')) AS bid, data
                            FROM notifications
                            WHERE type = 'SYSTEM'
                              AND data IS NOT NULL
                              AND JSON_UNQUOTE(JSON_EXTRACT(data, '$.broadcast_id')) IN ({placeholders})
                            """,
                            tuple(bids),
                        )
                        for mrow in await cur.fetchall():
                            bid = mrow.get("bid")
                            if not bid or bid in meta_by_bid:
                                continue
                            raw_meta = mrow.get("data")
                            if isinstance(raw_meta, str):
                                try:
                                    raw_meta = json.loads(raw_meta)
                                except Exception:
                                    raw_meta = None
                            if isinstance(raw_meta, dict):
                                meta_by_bid[bid] = raw_meta

                    for tr in table_rows:
                        tr["send_email"] = bool(tr.get("send_email", False))
                        extra = meta_by_bid.get(tr["broadcast_id"], {})
                        tr["target_scope"] = extra.get("target_scope", "ALL")
                        tr["recipient_emails"] = extra.get("recipient_emails") or []
                    return table_rows

                # Fallback for legacy broadcasts created prior to system_broadcasts table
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
                        "SELECT title FROM system_broadcasts WHERE broadcast_id = %s LIMIT 1",
                        (broadcast_id,),
                    )
                    bc_row = await cur.fetchone()
                    await cur.execute(
                        """
                        SELECT title FROM notifications
                        WHERE type = 'SYSTEM' AND JSON_UNQUOTE(JSON_EXTRACT(data, '$.broadcast_id')) = %s
                        LIMIT 1
                        """,
                        (broadcast_id,),
                    )
                    notif_sample = await cur.fetchone()
                    title = (bc_row or notif_sample or {}).get("title")
                    if not bc_row and not notif_sample:
                        await conn.rollback()
                        return {"deleted_count": 0, "title": None}

                    await cur.execute(
                        "DELETE FROM system_broadcasts WHERE broadcast_id = %s",
                        (broadcast_id,),
                    )
                    bc_deleted = cur.rowcount
                    await cur.execute(
                        """
                        DELETE FROM notifications
                        WHERE type = 'SYSTEM' AND JSON_UNQUOTE(JSON_EXTRACT(data, '$.broadcast_id')) = %s
                        """,
                        (broadcast_id,),
                    )
                    deleted_count = cur.rowcount or bc_deleted
                await conn.commit()
                return {"deleted_count": deleted_count, "title": title}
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
