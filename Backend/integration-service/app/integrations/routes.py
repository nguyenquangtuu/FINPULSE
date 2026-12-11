import asyncio
import logging
from typing import Optional
from fastapi import APIRouter, Depends, File, Header, Query, Request, Response, UploadFile

from app.core.config import settings
from app.core.errors import AppError, success
from app.core.logo_storage import MAX_LOGO_BYTES
from app.core.security import get_current_user_claims, require_admin_claims, verify_internal_key
from app.integrations.repository import IntegrationRepository
from app.integrations.schemas import (
    AdminAppCreateRequest,
    AdminAppUpdateRequest,
    BatchRecordBillsRequest,
    CreateConnectionRequest,
    InboundWebhookPushRequest,
    RecordSyncedBillExpenseRequest,
    RelinkConnectionRequest,
    UpdateConnectionRequest,
    UpdateItemResolutionRequest,
)
from app.integrations.service import IntegrationService, get_http_client

logger = logging.getLogger("integration-service.routes")
router = APIRouter()


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    buf = bytearray()
    chunk_size = 64 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise AppError("LOGO_TOO_LARGE", "Dung lượng ảnh biểu tượng vượt quá giới hạn 5MB", status_code=400)
    return bytes(buf)


async def _emit_admin_audit(claims: dict, action: str, target_label: str, detail: str, request: Request):
    ip = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or (
        request.client.host if request.client else "127.0.0.1"
    )
    client = get_http_client()
    for attempt in range(2):
        try:
            r = await client.post(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/audit-logs",
                json={
                    "admin_id": claims.get("sub"),
                    "admin_email": claims.get("email") or "admin",
                    "action": action,
                    "target_type": "INTEGRATION_APP",
                    "target_label": target_label,
                    "detail": detail,
                    "ip_address": ip[:50],
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=2.5,
            )
            if r.status_code == 200:
                return
        except Exception as exc:
            if attempt == 1:
                logger.debug("Admin audit log emission skipped (%s): %s", action, exc)
        if attempt == 0:
            await asyncio.sleep(0.2)


# --- PUBLIC APP LOGO STREAMING (Safe headers, cached, served via Gateway) ---
@router.get("/apps/{app_id}/logo")
async def stream_app_logo(app_id: str):
    raw_bytes, mime_type = await IntegrationService.get_app_logo_content(app_id)
    return Response(
        content=raw_bytes,
        media_type=mime_type,
        headers={
            "Cache-Control": "public, max-age=300",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        },
    )


# --- USER APP CATALOG & LINKED CONNECTIONS ---
@router.get("/apps")
async def list_available_apps(claims: dict = Depends(get_current_user_claims)):
    items = await IntegrationService.list_public_apps(user_id=claims["sub"])
    return success(data=items)


@router.get("/connections")
async def list_my_connections(claims: dict = Depends(get_current_user_claims)):
    items = await IntegrationService.list_user_connections(claims["sub"])
    return success(data=items)


@router.post("/connections")
async def create_connection(
    payload: CreateConnectionRequest,
    claims: dict = Depends(get_current_user_claims),
):
    created = await IntegrationService.create_connection(claims["sub"], payload.model_dump())
    return success(data=created, message="Liên kết ứng dụng thành công")


@router.put("/connections/{connection_id}")
async def update_connection(
    connection_id: str,
    payload: UpdateConnectionRequest,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await IntegrationService.update_connection(
        connection_id, claims["sub"], payload.model_dump(exclude_unset=True)
    )
    return success(data=updated, message="Cập nhật liên kết thành công")


@router.delete("/connections/{connection_id}")
async def delete_connection(
    connection_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    res = await IntegrationService.delete_connection_with_cascade(
        connection_id=connection_id,
        user_id=claims["sub"],
        cascade_to_finance=True,
    )
    return success(data=res, message="Đã ngắt kết nối")


@router.post("/connections/{connection_id}/sync")
async def sync_connection_external_data(
    connection_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    data = await IntegrationService.sync_connection_from_provider(connection_id, claims["sub"])
    return success(data=data, message="Đã cập nhật dữ liệu mới nhất")


@router.post("/connections/{connection_id}/relink")
async def relink_connection(
    connection_id: str,
    payload: Optional[RelinkConnectionRequest] = None,
    claims: dict = Depends(get_current_user_claims),
):
    data = await IntegrationService.relink_connection(
        connection_id=connection_id,
        user_id=claims["sub"],
        payload=payload.model_dump(exclude_unset=True) if payload else {},
    )
    return success(data=data, message="Đã kết nối lại thành công")


@router.get("/connections/{connection_id}/items")
async def list_connection_synced_items(
    connection_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    items = await IntegrationService.list_connection_synced_items(connection_id, claims["sub"])
    return success(data=items)


@router.post("/connections/{connection_id}/items/{item_id}/record-expense")
async def record_synced_bill_to_ledger(
    connection_id: str,
    item_id: str,
    payload: RecordSyncedBillExpenseRequest,
    claims: dict = Depends(get_current_user_claims),
):
    res = await IntegrationService.record_paid_bill_to_ledger(
        connection_id=connection_id,
        item_id=item_id,
        user_id=claims["sub"],
        payload=payload.model_dump(exclude_unset=True),
    )
    if res.get("matched_existing"):
        msg = "Đã khớp hóa đơn với giao dịch có sẵn trong Sổ thu chi (không tạo trùng)"
    elif res.get("already_recorded"):
        msg = "Khoản hóa đơn này đã có trong Sổ thu chi trước đó"
    else:
        msg = "Đã ghi hóa đơn vào Sổ thu chi"
    return success(data=res, message=msg)


@router.post("/connections/{connection_id}/items/batch-record")
async def batch_record_synced_bills(
    connection_id: str,
    payload: BatchRecordBillsRequest,
    claims: dict = Depends(get_current_user_claims),
):
    res = await IntegrationService.batch_record_paid_bills(
        connection_id=connection_id,
        user_id=claims["sub"],
        payload=payload.model_dump(exclude_unset=True),
    )
    return success(data=res, message="Đã xử lý ghi sổ hàng loạt")


@router.patch("/connections/{connection_id}/items/{item_id}/resolution")
async def update_synced_item_resolution(
    connection_id: str,
    item_id: str,
    payload: UpdateItemResolutionRequest,
    claims: dict = Depends(get_current_user_claims),
):
    updated = await IntegrationService.update_synced_item_resolution(
        connection_id=connection_id,
        item_id=item_id,
        user_id=claims["sub"],
        resolution=payload.resolution,
    )
    msg = "Đã bỏ qua khoản này" if payload.resolution == "IGNORED" else "Đã đưa lại vào danh sách chờ xử lý"
    return success(data=updated, message=msg)


# --- PUBLIC INBOUND WEBHOOK RECEIVER FOR EXTERNAL APPS (TDTU Tuition, EVN, FPT, SePay...) ---
@router.post("/webhooks/{app_id}/push")
async def receive_external_provider_push(
    app_id: str,
    payload: InboundWebhookPushRequest,
    x_webhook_secret: Optional[str] = Header(None, alias="X-Webhook-Secret"),
):
    res = await IntegrationService.ingest_inbound_webhook_push(
        app_id=app_id.strip().lower(),
        provided_secret=x_webhook_secret,
        payload=payload.model_dump(),
    )
    return success(data=res, message="Đã tiếp nhận dữ liệu đồng bộ từ hệ thống đối tác")


# --- ADMIN INTEGRATION CATALOG & ENCRYPTED SECRET VAULT ---
@router.get("/admin/apps")
async def admin_list_apps(claims: dict = Depends(require_admin_claims)):
    data = await IntegrationService.list_admin_apps()
    return success(data=data)


@router.post("/admin/apps")
async def admin_create_app(
    payload: AdminAppCreateRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    created = await IntegrationService.create_admin_app(payload.model_dump())
    await _emit_admin_audit(
        claims,
        action="CREATE_INTEGRATION_APP",
        target_label=created["app_id"],
        detail=f"Thêm ứng dụng tích hợp mới: {created['name']} ({created['app_group']})",
        request=request,
    )
    return success(data=created, message="Tạo ứng dụng tích hợp mới thành công")


@router.put("/admin/apps/{app_id}")
async def admin_update_app(
    app_id: str,
    payload: AdminAppUpdateRequest,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    updated = await IntegrationService.update_admin_app(app_id, payload.model_dump(exclude_unset=True))
    await _emit_admin_audit(
        claims,
        action="UPDATE_INTEGRATION_APP",
        target_label=app_id,
        detail=f"Cập nhật cấu hình / khóa bí mật ứng dụng tích hợp: {updated['name']}",
        request=request,
    )
    return success(data=updated, message="Cập nhật ứng dụng tích hợp thành công")


@router.post("/admin/apps/{app_id}/logo")
async def admin_upload_app_logo(
    app_id: str,
    request: Request,
    file: UploadFile = File(...),
    claims: dict = Depends(require_admin_claims),
):
    raw_bytes = await _read_bounded_upload(file, MAX_LOGO_BYTES)
    updated = await IntegrationService.upload_admin_app_logo(app_id, raw_bytes)
    await _emit_admin_audit(
        claims,
        action="UPLOAD_INTEGRATION_APP_LOGO",
        target_label=app_id,
        detail=f"Tải lên ảnh biểu tượng mới cho ứng dụng {updated['name']} lên MinIO",
        request=request,
    )
    return success(data=updated, message="Đã lưu ảnh biểu tượng ứng dụng lên MinIO")


# --- INTERNAL INTER-SERVICE SOA ENDPOINTS ---
@router.get("/internal/stats", dependencies=[Depends(verify_internal_key)])
async def get_integration_stats_internal():
    stats = await IntegrationRepository.get_platform_stats()
    return success(data=stats)


@router.post("/internal/connections/sync-due", dependencies=[Depends(verify_internal_key)])
async def sync_due_connections_internal(
    bank_interval_minutes: Optional[int] = Query(None, ge=1, le=1440),
    bill_interval_minutes: Optional[int] = Query(None, ge=1, le=10080),
):
    res = await IntegrationService.sync_due_connections_batch(
        bank_interval_minutes=bank_interval_minutes,
        bill_interval_minutes=bill_interval_minutes,
    )
    return success(data=res, message="Đã hoàn tất đợt quét đồng bộ định kỳ")


@router.delete("/internal/connections/by-wallet/{wallet_id}", dependencies=[Depends(verify_internal_key)])
async def cascade_delete_connection_by_wallet_internal(
    wallet_id: str,
    user_id: Optional[str] = Query(None),
):
    removed = await IntegrationService.delete_connection_by_wallet_internal(wallet_id, user_id=user_id)
    return success(data={"removed": removed}, message="Đã đồng bộ gỡ liên kết theo ví")


@router.delete("/internal/users/{user_id}", dependencies=[Depends(verify_internal_key)])
async def purge_user_integrations_internal(user_id: str):
    deleted = await IntegrationRepository.delete_user_connections(user_id)
    return success(data={"deleted_connections": deleted}, message="Đã xóa toàn bộ liên kết ứng dụng của người dùng")
