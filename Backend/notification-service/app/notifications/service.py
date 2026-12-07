import asyncio
import logging
import uuid
from typing import Dict, Any, List, Optional
from app.notifications.repository import NotificationRepository, get_http_client
from app.core.websocket import ws_manager
from app.core.email import send_alert_email
from app.core.config import settings

logger = logging.getLogger("notification-service.service")

# Strong references for fire-and-forget asyncio tasks so Python GC never collects in-flight email deliveries
_BG_TASKS: set[asyncio.Task] = set()


def _spawn_bg_task(coro):
    task = asyncio.create_task(coro)
    _BG_TASKS.add(task)
    task.add_done_callback(_BG_TASKS.discard)
    return task


class NotificationService:
    @staticmethod
    async def process_budget_alert(payload: dict) -> dict:
        user_id = payload["user_id"]
        threshold = payload["threshold"]
        category_name = payload["category_name"]
        spent = payload["current_spent"]
        limit = payload["amount_limit"]
        pct = payload["percentage"]

        title = f"⚠️ Cảnh báo ngân sách: Đạt {threshold}% hạn mức"
        if threshold >= 100:
            title = f"🚨 VƯỢT NGÂN SÁCH ({pct}%): {category_name}"

        content = (
            f"Chi tiêu cho '{category_name}' hiện tại là {spent:,.0f} VND / "
            f"{limit:,.0f} VND ({pct}% hạn mức). Vui lòng cân nhắc điều chỉnh chi tiêu!"
        )

        record = await NotificationRepository.create(
            user_id=user_id,
            notif_type="BUDGET_WARNING",
            title=title,
            content=content,
            data=payload,
        )

        await ws_manager.send_to_user(user_id, {"event": "BUDGET_ALERT", "notification": record})

        prefs = await NotificationRepository.get_preferences(user_id)
        if prefs.get("email_alerts_enabled", True):
            user_email = await NotificationService._get_user_email(user_id)
            if user_email:
                email_body = f"""Xin chào,

{title}

{content}

Chu kỳ ngân sách của bạn đang được giám sát chặt chẽ trên FINPULSE.
Đăng nhập ngay để xem chi tiết biểu đồ chi tiêu: {settings.FRONTEND_URL}

Trân trọng,
Hệ thống Cảnh báo Tài chính FINPULSE
"""
                _spawn_bg_task(send_alert_email(user_email, title, email_body))

        return record

    @staticmethod
    async def process_daily_reminder(
        user_id: str,
        title: str,
        content: str,
        prefetched_prefs: Optional[dict] = None,
        known_email: Optional[str] = None,
    ) -> dict:
        record = await NotificationRepository.create(
            user_id=user_id,
            notif_type="REMINDER",
            title=title,
            content=content,
        )

        await ws_manager.send_to_user(user_id, {"event": "DAILY_REMINDER", "notification": record})

        prefs = prefetched_prefs if prefetched_prefs is not None else await NotificationRepository.get_preferences(user_id)
        if prefs.get("email_alerts_enabled", True):
            user_email = known_email or await NotificationService._get_user_email(user_id)
            if user_email:
                _spawn_bg_task(
                    send_alert_email(user_email, title, f"{content}\n\nTruy cập FINPULSE để ghi sổ thu chi!")
                )

        return record

    @staticmethod
    async def broadcast_daily_reminder(title: str, content: str) -> int:
        sent_count = 0
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/active",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            if resp.status_code == 200:
                users = resp.json().get("data", [])
                uids = [u["user_id"] for u in users]
                prefs_map = await NotificationRepository.get_preferences_map_for_users(uids)
                for u in users:
                    uid = u["user_id"]
                    prefs = prefs_map.get(uid) or {"daily_reminder_enabled": True, "email_alerts_enabled": True}
                    if prefs.get("daily_reminder_enabled", True):
                        await NotificationService.process_daily_reminder(
                            uid,
                            title,
                            content,
                            prefetched_prefs=prefs,
                            known_email=u.get("email") or "",
                        )
                        sent_count += 1
        except Exception as e:
            logger.warning(f"Error broadcasting daily reminder: {e}")
        return sent_count

    @staticmethod
    async def _send_broadcast_emails_bg(emails: List[str], subject: str, body: str):
        sem = asyncio.Semaphore(8)

        async def _send_one(addr: str):
            async with sem:
                await send_alert_email(addr, subject, body)

        await asyncio.gather(*(_send_one(e) for e in emails if e), return_exceptions=True)

    @staticmethod
    async def broadcast_system_announcement(
        title: str,
        content: str,
        send_email: bool = False,
        recipient_emails: list[str] | None = None,
        sent_by_email: str = "",
    ) -> Dict[str, Any]:
        broadcast_id = str(uuid.uuid4())
        recipients: List[Dict[str, Any]] = []
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/active",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            if resp.status_code == 200:
                all_active = resp.json().get("data", [])
                if recipient_emails:
                    wanted = {e.strip().lower() for e in recipient_emails if e and e.strip()}
                    recipients = [u for u in all_active if (u.get("email") or "").lower() in wanted]
                else:
                    recipients = [u for u in all_active if u.get("role") != "ADMIN"]
        except Exception as e:
            logger.warning(f"Error fetching active users for system broadcast: {e}")

        recipient_ids = [u["user_id"] for u in recipients]
        records = await NotificationRepository.create_many_system_broadcast(
            broadcast_id=broadcast_id,
            title=title,
            content=content,
            recipient_ids=recipient_ids,
            send_email=send_email,
            sent_by_email=sent_by_email,
        )

        if records:
            await asyncio.gather(
                *(ws_manager.send_to_user(rec["user_id"], {"event": "SYSTEM_BROADCAST", "notification": rec}) for rec in records),
                return_exceptions=True,
            )

        if send_email:
            email_list = [u.get("email", "") for u in recipients if u.get("email")]
            if email_list:
                _spawn_bg_task(
                    NotificationService._send_broadcast_emails_bg(
                        email_list,
                        f"[FINPULSE] {title}",
                        f"{content}\n\n---\nThông báo từ Quản trị hệ thống FINPULSE ({settings.FRONTEND_URL})",
                    )
                )

        return {
            "broadcast_id": broadcast_id,
            "title": title,
            "content": content,
            "recipient_count": len(recipient_ids),
            "send_email": send_email,
            "sent_by_email": sent_by_email,
        }

    @staticmethod
    async def _get_user_email(user_id: str) -> str:
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/{user_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
            if resp.status_code == 200:
                return resp.json().get("data", {}).get("email", "")
        except Exception as e:
            logger.warning(f"Could not retrieve email for user {user_id}: {e}")
        return ""
