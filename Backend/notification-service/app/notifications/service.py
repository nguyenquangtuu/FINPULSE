import logging
import uuid
import httpx
from typing import Dict, Any, List
from app.notifications.repository import NotificationRepository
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
Đăng nhập ngay để xem chi tiết biểu đồ chi tiêu: {settings.FRONTEND_URL}

Trân trọng,
Hệ thống Cảnh báo Tài chính FINPULSE
"""
                await send_alert_email(user_email, title, email_body)

        return record

    @staticmethod
    async def process_daily_reminder(user_id: str, title: str, content: str) -> dict:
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
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(
                    f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/active",
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
                if resp.status_code == 200:
                    users = resp.json().get("data", [])
                    for u in users:
                        uid = u["user_id"]
                        prefs = await NotificationRepository.get_preferences(uid)
                        if prefs.get("daily_reminder_enabled", True):
                            await NotificationService.process_daily_reminder(uid, title, content)
                            sent_count += 1
        except Exception as e:
            logger.warning(f"Error broadcasting daily reminder: {e}")
        return sent_count

    @staticmethod
    async def broadcast_system_announcement(
        title: str,
        content: str,
        send_email: bool = False,
        sent_by_email: str = "",
    ) -> Dict[str, Any]:
        broadcast_id = str(uuid.uuid4())
        recipients: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(
                    f"{settings.AUTH_SERVICE_URL}/api/auth/internal/users/active",
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
                if resp.status_code == 200:
                    all_active = resp.json().get("data", [])
                    recipients = [u for u in all_active if u.get("role") != "ADMIN"]
        except Exception as e:
            logger.warning(f"Error fetching active users for system broadcast: {e}")

        recipient_count = len(recipients)
        batch_meta = {
            "broadcast_id": broadcast_id,
            "recipient_count": recipient_count,
            "send_email": send_email,
            "sent_by_email": sent_by_email,
        }

        for u in recipients:
            uid = u["user_id"]
            record = await NotificationRepository.create(
                user_id=uid,
                notif_type="SYSTEM",
                title=title,
                content=content,
                data=batch_meta,
            )
            await ws_manager.send_to_user(uid, {"event": "SYSTEM_BROADCAST", "notification": record})
            if send_email and u.get("email"):
                await send_alert_email(
                    u["email"],
                    f"[FINPULSE] {title}",
                    f"{content}\n\n---\nThông báo từ Quản trị hệ thống FINPULSE ({settings.FRONTEND_URL})",
                )

        return {
            "broadcast_id": broadcast_id,
            "title": title,
            "content": content,
            "recipient_count": recipient_count,
            "send_email": send_email,
            "sent_by_email": sent_by_email,
        }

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
