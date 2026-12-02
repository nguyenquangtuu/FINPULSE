import hmac
from typing import Optional
from fastapi import APIRouter, Depends, Header, Request

from app.core.config import settings
from app.core.security import get_current_user_claims, verify_internal_key
from app.core.errors import success, AppError
from app.bankhub.schemas import (
    LinkTokenRequest,
    SandboxMockTransactionRequest,
    WebhookSetupRequest,
)
from app.bankhub.repository import BankHubRepository
from app.bankhub.service import BankHubService
from app.bankhub.sepay_client import sepay_client

router = APIRouter()


@router.get("/status")
async def get_bankhub_config_status(claims: dict = Depends(get_current_user_claims)):
    return success(
        data={
            "env": settings.SEPAY_ENV,
            "base_url": settings.SEPAY_BASE_URL,
            "provider": "SEPAY_BANKHUB",
        }
    )


@router.post("/link-token")
async def create_link_token(
    payload: LinkTokenRequest,
    claims: dict = Depends(get_current_user_claims),
):
    session = await BankHubService.create_link_session(
        user_id=claims["sub"],
        email=claims.get("email", ""),
        purpose=payload.purpose,
        target_wallet_id=payload.target_wallet_id,
        connection_id=payload.connection_id,
        redirect_uri=payload.redirect_uri,
    )
    return success(data=session, message="Khởi tạo phiên liên kết SePay Bank Hub thành công")


@router.get("/connections")
async def list_connections(claims: dict = Depends(get_current_user_claims)):
    items = await BankHubRepository.list_connections(claims["sub"])
    return success(data=items)


@router.post("/connections/refresh")
async def refresh_connections(claims: dict = Depends(get_current_user_claims)):
    items = await BankHubService.refresh_connections_from_sepay(claims["sub"])
    return success(data=items, message="Đã đồng bộ danh sách tài khoản ngân hàng từ SePay")


@router.post("/connections/{connection_id}/sync")
async def sync_connection_transactions(
    connection_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    res = await BankHubService.sync_connection_transactions(connection_id, claims["sub"])
    return success(data=res, message="Đồng bộ giao dịch từ SePay Bank Hub thành công")


@router.post("/connections/{connection_id}/unlink")
async def unlink_connection(
    connection_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    conn = await BankHubRepository.get_connection(connection_id, claims["sub"])
    if not conn:
        raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy kết nối ngân hàng", status_code=404)

    session = await BankHubService.create_link_session(
        user_id=claims["sub"],
        email=claims.get("email", ""),
        purpose="UNLINK_BANK_ACCOUNT",
        connection_id=connection_id,
    )
    return success(data=session, message="Tạo phiên hủy liên kết SePay Bank Hub thành công")


@router.post("/connections/{connection_id}/reactivate")
async def reactivate_connection(
    connection_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    conn = await BankHubRepository.get_connection(connection_id, claims["sub"])
    if not conn:
        raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy kết nối ngân hàng", status_code=404)

    if conn["status"] == "UNLINKED":
        session = await BankHubService.create_link_session(
            user_id=claims["sub"],
            email=claims.get("email", ""),
            purpose="LINK_BANK_ACCOUNT",
            target_wallet_id=conn.get("wallet_id"),
        )
        return success(data=session, message="Tạo phiên liên kết lại SePay Bank Hub thành công")

    session = await BankHubService.create_link_session(
        user_id=claims["sub"],
        email=claims.get("email", ""),
        purpose="REACTIVATE_BANK_ACCOUNT",
        connection_id=connection_id,
    )
    return success(data=session, message="Tạo phiên kích hoạt lại SePay Bank Hub thành công")


def _const_time_eq(provided: Optional[str], expected: Optional[str]) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


@router.post("/webhook-config")
async def register_sepay_webhook(
    payload: WebhookSetupRequest,
    claims: dict = Depends(get_current_user_claims),
):
    if str(claims.get("role", "")).upper() != "ADMIN":
        raise AppError("FORBIDDEN", "Chỉ quản trị viên mới có quyền cấu hình Webhook hệ thống", status_code=403)
    target_url = payload.webhook_url or f"{settings.PUBLIC_GATEWAY_URL.rstrip('/')}/api/bankhub/webhooks/events"
    res = await sepay_client.setup_webhook(target_url, settings.SEPAY_WEBHOOK_SECRET, payload.allow_events)
    return success(data=res, message="Đăng ký Webhook với SePay Bank Hub thành công")


@router.post("/sandbox/mock-transaction")
async def create_sandbox_mock_transaction(
    payload: SandboxMockTransactionRequest,
    claims: dict = Depends(get_current_user_claims),
):
    res = await BankHubService.trigger_sandbox_mock_transaction(
        user_id=claims["sub"],
        connection_id=payload.connection_id,
        transfer_type=payload.transfer_type,
        amount=float(payload.amount),
        content=payload.content,
    )
    return success(data=res, message="Tạo giao dịch giả lập trên SePay Sandbox thành công")


# --- PUBLIC SEPAY WEBHOOKS ---
@router.post("/webhooks/events")
async def receive_bankhub_event_webhook(
    request: Request,
    x_secret_key: Optional[str] = Header(None),
):
    if not settings.SEPAY_WEBHOOK_SECRET:
        raise AppError("WEBHOOK_SECRET_NOT_CONFIGURED", "Chưa cấu hình SEPAY_WEBHOOK_SECRET", status_code=503)
    if not _const_time_eq(x_secret_key, settings.SEPAY_WEBHOOK_SECRET):
        raise AppError("INVALID_WEBHOOK_SECRET", "X-Secret-Key không hợp lệ", status_code=401)
    payload = await request.json()
    res = await BankHubService.handle_bankhub_event_webhook(payload)
    return success(data=res, message="Webhook event received")


@router.post("/webhooks/transactions")
async def receive_bankhub_transaction_ipn(
    request: Request,
    authorization: Optional[str] = Header(None),
):
    if not settings.SEPAY_IPN_API_KEY:
        raise AppError("IPN_KEY_NOT_CONFIGURED", "Chưa cấu hình SEPAY_IPN_API_KEY", status_code=503)

    expected_auth = f"Apikey {settings.SEPAY_IPN_API_KEY}"
    provided_auth = authorization.strip() if authorization else None
    if not _const_time_eq(provided_auth, expected_auth):
        raise AppError("INVALID_IPN_CREDENTIALS", "Xác thực Webhook IPN thất bại", status_code=401)

    payload = await request.json()
    res = await BankHubService.handle_transaction_webhook(payload)
    return success(data=res, message="Transaction IPN received")


# --- INTERNAL INTER-SERVICE CALLS ---
@router.post("/internal/sync-all", dependencies=[Depends(verify_internal_key)])
async def sync_all_internal():
    res = await BankHubService.sync_all_active_connections()
    return success(data=res, message="Hoàn tất đồng bộ định kỳ Bank Hub")
