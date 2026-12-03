import logging
import httpx
from datetime import datetime, timezone
from zoneinfo import ZoneInfoNotFoundError
from typing import Dict, Any, Optional
from app.notifications.repository import NotificationRepository
from app.notifications.scheduling import due_reminder_date
from app.core.websocket import ws_manager
from app.core.email import send_alert_email
from app.core.config import settings

logger = logging.getLogger("notification-service.service")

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

        # 1. Save in-app notification
        record = await NotificationRepository.create(
            user_id=user_id,
            notif_type="BUDGET_WARNING",
            title=title,
            content=content,
            data=payload,
        )

        # 2. Push real-time WebSocket
        ws_msg = {
            "event": "BUDGET_ALERT",
            "notification": record,
        }
        await ws_manager.send_to_user(user_id, ws_msg)

        # 3. Check preferences & Send Email via SMTP
        prefs = await NotificationRepository.get_preferences(user_id)
        if prefs.get("email_alerts_enabled", True):
            user_email = await NotificationService._get_user_email(user_id)
            if user_email:
                email_body = f"""Xin chào,

{title}

{content}

Chu kỳ ngân sách của bạn đang được giám sát chặt chẽ trên FINPULSE.
Đăng nhập ngay để xem chi tiết biểu đồ chi tiêu: http://localhost:3000

Trân trọng,
Hệ thống Cảnh báo Tài chính FINPULSE
"""
                await send_alert_email(user_email, title, email_body)

        return record

    @staticmethod
    async def process_daily_reminder(
        user_id: str,
        title: str,
        content: str,
        reminder_date: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if reminder_date:
            record = await NotificationRepository.create_daily_reminder_once(
                user_id=user_id,
                reminder_date=reminder_date,
                title=title,
                content=content,
            )
            if record is None:
                return None
        else:
            record = await NotificationRepository.create(
                user_id=user_id,
                notif_type="REMINDER",
                title=title,
                content=content,
            )

        # Push WebSocket
        await ws_manager.send_to_user(user_id, {"event": "DAILY_REMINDER", "notification": record})

        # Send email if enabled
        prefs = await NotificationRepository.get_preferences(user_id)
        if prefs.get("email_alerts_enabled", True):
            user_email = await NotificationService._get_user_email(user_id)
            if user_email:
                await send_alert_email(user_email, title, f"{content}\n\nTruy cập FINPULSE để ghi sổ thu chi!")

        return record

    @staticmethod
    async def broadcast_daily_reminder(title: str, content: str) -> int:
        sent_count = 0
        now = datetime.now(timezone.utc)
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/active",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            )
            resp.raise_for_status()
            users = resp.json().get("data", [])

        failures = []
        for user in users:
            user_id = user["user_id"]
            prefs = await NotificationRepository.get_preferences(user_id)
            if not prefs.get("daily_reminder_enabled", True):
                continue
            try:
                reminder_date = due_reminder_date(
                    now,
                    prefs.get("daily_reminder_time", "20:00"),
                    prefs.get("timezone", "Asia/Ho_Chi_Minh"),
                )
            except (ValueError, ZoneInfoNotFoundError) as exc:
                logger.error("Invalid reminder schedule for user %s: %s", user_id, exc)
                failures.append(user_id)
                continue
            if reminder_date is None:
                continue

            try:
                record = await NotificationService.process_daily_reminder(
                    user_id,
                    title,
                    content,
                    reminder_date=reminder_date.isoformat(),
                )
                if record is not None:
                    sent_count += 1
            except Exception:
                logger.exception("Could not send daily reminder to user %s", user_id)
                failures.append(user_id)

        if failures:
            raise RuntimeError(f"Daily reminders failed for {len(failures)} user(s)")
        return sent_count

    @staticmethod
    async def _get_user_email(user_id: str) -> str:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(
                    f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/{user_id}",
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
                if resp.status_code == 200:
                    return resp.json().get("data", {}).get("email", "")
        except Exception as e:
            logger.warning(f"Could not retrieve email for user {user_id}: {e}")
        return ""
