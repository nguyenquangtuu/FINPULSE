import asyncio
import logging
import httpx
from fastapi import APIRouter, Depends, Query, Request, WebSocket, WebSocketDisconnect
from app.notifications.schemas import (
    BudgetAlertPayload,
    ReminderPayload,
    NotificationPreferenceUpdate,
    SystemBroadcastPayload,
    InitPreferencesPayload,
    DirectUserNotificationPayload,
)
from app.notifications.service import NotificationService
from app.notifications.repository import NotificationRepository, get_http_client
from app.core.config import settings
from app.core.websocket import ws_manager
from app.core.security import get_current_user_claims, require_admin_claims, verify_internal_key, decode_token
from app.core.errors import success, AppError

logger = logging.getLogger("notification-service.routes")
router = APIRouter()

async def _emit_admin_audit(claims: dict, action: str, target_label: str, detail: str, request: Request):
    ip = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or (request.client.host if request.client else "127.0.0.1")
    client = get_http_client()
    for attempt in range(2):
        try:
            r = await client.post(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/audit-logs",
                json={
                    "admin_id": claims.get("sub"),
                    "admin_email": claims.get("email") or "admin",
                    "action": action,
                    "target_type": "BROADCAST",
                    "target_label": target_label,
                    "detail": detail,
                    "ip_address": ip[:50],
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=2.5,
            )
            if r.status_code == 200:
                return
        except Exception as e:
            if attempt == 1:
                logger.warning(f"Failed to emit admin audit log ({action}): {e}")
        if attempt == 0:
            await asyncio.sleep(0.25)

# --- WEB APP NOTIFICATION CENTER ---
@router.get("")
async def list_notifications(
    limit: int = Query(50, ge=1, le=100),
    claims: dict = Depends(get_current_user_claims),
):
    notifications = await NotificationRepository.list_for_user(claims["sub"], limit)
    return success(data=notifications)

@router.put("/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    await NotificationRepository.mark_as_read(notification_id, claims["sub"])
    return success(message="Đã đánh dấu đã đọc")

@router.put("/read-all")
async def mark_all_notifications_read(claims: dict = Depends(get_current_user_claims)):
    await NotificationRepository.mark_all_as_read(claims["sub"])
    return success(message="Đã đánh dấu đọc tất cả thông báo")

@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    await NotificationRepository.delete(notification_id, claims["sub"])
    return success(message="Xóa thông báo thành công")

@router.get("/preferences")
async def get_preferences(claims: dict = Depends(get_current_user_claims)):
    prefs = await NotificationRepository.get_preferences(claims["sub"])
    return success(data=prefs)

@router.put("/preferences")
async def update_preferences(
    payload: NotificationPreferenceUpdate,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await NotificationRepository.update_preferences(claims["sub"], payload.model_dump(exclude_unset=True))
    return success(data=updated, message="Cập nhật cài đặt thông báo thành công")

# --- ADMIN SYSTEM BROADCAST ---
@router.post("/admin/broadcast")
async def admin_send_system_broadcast(
    payload: SystemBroadcastPayload,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    result = await NotificationService.broadcast_system_announcement(
        title=payload.title.strip(),
        content=payload.content.strip(),
        send_email=payload.send_email,
        sent_by_email=claims.get("email", ""),
        recipient_emails=payload.recipient_emails,
    )
    targeted_list = result.get("recipient_emails") or []
    audit_detail = (
        f"Gửi thông báo đích danh tới {', '.join(targeted_list[:4])}"
        + (f" (+{len(targeted_list) - 4} email)" if len(targeted_list) > 4 else "")
        if targeted_list
        else f"Gửi thông báo toàn hệ thống tới {result['recipient_count']} người dùng"
    )
    await _emit_admin_audit(
        claims,
        "SEND_BROADCAST",
        result["title"],
        audit_detail,
        request,
    )
    return success(data=result, message=f"Đã phát thông báo tới {result['recipient_count']} người dùng")

@router.get("/admin/broadcasts")
async def admin_list_system_broadcasts(
    limit: int = Query(30, ge=1, le=100),
    claims: dict = Depends(require_admin_claims),
):
    history = await NotificationRepository.list_system_broadcast_history(limit=limit)
    return success(data=history)

@router.delete("/admin/broadcasts/{broadcast_id}")
async def admin_recall_system_broadcast(
    broadcast_id: str,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    recalled = await NotificationRepository.delete_system_broadcast(broadcast_id)
    if not recalled["deleted_count"]:
        raise AppError("BROADCAST_NOT_FOUND", "Không tìm thấy đợt thông báo cần thu hồi", status_code=404)
    await _emit_admin_audit(
        claims,
        "RECALL_BROADCAST",
        recalled["title"] or broadcast_id,
        f"Thu hồi {recalled['deleted_count']} thông báo đã phát",
        request,
    )
    return success(data=recalled, message="Đã thu hồi đợt thông báo hệ thống")

# --- INTERNAL INTER-SERVICE CALLS ---
@router.delete("/internal/users/{user_id}", dependencies=[Depends(verify_internal_key)])
async def purge_user_notifications_internal(user_id: str):
    purged = await NotificationRepository.purge_user_data(user_id)
    return success(data=purged, message="Đã xóa dữ liệu thông báo của người dùng")
@router.get("/internal/broadcasts", dependencies=[Depends(verify_internal_key)])
async def list_broadcasts_internal(limit: int = Query(5, ge=1, le=20)):
    history = await NotificationRepository.list_system_broadcast_history(limit=limit)
    return success(data=history)

@router.get("/internal/preferences/{user_id}", dependencies=[Depends(verify_internal_key)])
async def get_preferences_internal(user_id: str):
    prefs = await NotificationRepository.get_preferences(user_id)
    return success(data=prefs)

@router.post("/internal/preferences/{user_id}/init", dependencies=[Depends(verify_internal_key)])
async def init_preferences_internal(user_id: str, payload: InitPreferencesPayload):
    prefs = await NotificationRepository.init_default_preferences(
        user_id=user_id,
        alert_threshold=payload.alert_threshold,
        daily_reminder_time=payload.daily_reminder_time,
    )
    return success(data=prefs, message="Đã khởi tạo cấu hình thông báo mặc định")

@router.post("/internal/notify-user", dependencies=[Depends(verify_internal_key)])
async def notify_user_internal(payload: DirectUserNotificationPayload):
    record = await NotificationRepository.create(
        user_id=payload.user_id,
        notif_type=payload.type,
        title=payload.title,
        content=payload.content,
    )
    await ws_manager.send_to_user(payload.user_id, {"event": "NEW_NOTIFICATION", "notification": record})
    return success(data=record, message="Đã gửi thông báo tới người dùng")

@router.post("/internal/budget-alert", dependencies=[Depends(verify_internal_key)])
async def trigger_budget_alert_internal(payload: BudgetAlertPayload):
    record = await NotificationService.process_budget_alert(payload.model_dump())
    return success(data=record, message="Xử lý cảnh báo ngân sách thành công")

@router.post("/internal/remind-daily", dependencies=[Depends(verify_internal_key)])
async def trigger_daily_reminder_internal(payload: ReminderPayload):
    if payload.user_id:
        record = await NotificationService.process_daily_reminder(payload.user_id, payload.title, payload.content)
        return success(data=record, message="Gửi nhắc nhở thành công")
    count = await NotificationService.broadcast_daily_reminder(payload.title, payload.content)
    return success(data={"sent_count": count}, message=f"Đã gửi nhắc nhở tới {count} người dùng")

@router.post("/internal/remind-daily/dispatch", dependencies=[Depends(verify_internal_key)])
async def dispatch_due_daily_reminders(time_hhmm: str = Query(..., pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")):
    user_ids = await NotificationRepository.list_due_reminder_users(time_hhmm)
    logged_today: set[str] = set()
    if user_ids:
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/users/logged-today",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
            if resp.status_code == 200:
                logged_today = set(resp.json().get("data") or [])
        except Exception as e:
            logger.warning("Could not query logged-today users from finance-core: %s", e)

    sent_count = 0
    skipped_logged = 0
    for uid in user_ids:
        if uid in logged_today:
            skipped_logged += 1
            continue
        if not await NotificationRepository.claim_reminder_for_today(uid):
            continue
        await NotificationService.process_daily_reminder(
            uid,
            "Nhắc nhở ghi sổ thu chi hôm nay",
            "Đừng quên dành 1 phút cập nhật các khoản chi tiêu trong ngày trên FINPULSE nhé!",
        )
        sent_count += 1
    return success(
        data={"time": time_hhmm, "sent_count": sent_count, "skipped_logged_today": skipped_logged},
        message="Đã quét và gửi nhắc nhở đến hạn",
    )

# --- WEBSOCKET REAL-TIME ENDPOINT ---
@router.websocket("/ws")
async def websocket_notifications(websocket: WebSocket, token: str = Query(None), ticket: str = Query(None)):
    cred = ticket or token
    if not cred:
        await websocket.close(code=1008)
        return
    try:
        claims = decode_token(cred, expected_type="ws_or_access")
        user_id = claims["sub"]
    except Exception:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(user_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        ws_manager.disconnect(user_id, websocket)
