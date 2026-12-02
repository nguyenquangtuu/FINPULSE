import logging
import datetime
from typing import Optional, Dict, Any, List
from app.finance.repository import FinanceRepository, get_http_client
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("finance-core-service.service")

class FinanceService:
    @staticmethod
    async def create_transaction(user_id: str, payload: dict) -> dict:
        transaction, alerts = await FinanceRepository.create_transaction_atomic(user_id, payload)
        
        # Fire-and-forget or async notification push (NFR-03: Notification error must not block transaction)
        for alert in alerts:
            try:
                await FinanceService._dispatch_budget_alert(alert)
            except Exception as e:
                logger.warning(f"Failed to dispatch budget alert to notification-service: {e}")

        return transaction

    @staticmethod
    async def update_transaction(transaction_id: str, user_id: str, payload: dict) -> dict:
        transaction, alerts = await FinanceRepository.update_transaction_atomic(transaction_id, user_id, payload)
        if not transaction:
            raise AppError("TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch hoặc không có quyền thao tác", status_code=404)

        for alert in alerts:
            try:
                await FinanceService._dispatch_budget_alert(alert)
            except Exception as e:
                logger.warning(f"Failed to dispatch budget alert to notification-service: {e}")

        return transaction

    @staticmethod
    async def delete_transaction(transaction_id: str, user_id: str):
        success = await FinanceRepository.delete_transaction_atomic(transaction_id, user_id)
        if not success:
            raise AppError("TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch hoặc không có quyền thao tác", status_code=404)

    @staticmethod
    async def create_transfer(user_id: str, payload: dict) -> dict:
        trans_date = payload.get("transaction_date") or datetime.datetime.now()
        amount = payload["amount"]
        return await FinanceRepository.create_transfer_atomic(
            user_id=user_id,
            from_wallet_id=payload["from_wallet_id"],
            to_wallet_id=payload["to_wallet_id"],
            amount=amount,
            note=payload.get("note", ""),
            trans_date=trans_date,
            idempotency_key=payload.get("idempotency_key"),
        )

    @staticmethod
    async def list_wallets_with_summary(user_id: str) -> dict:
        wallets = await FinanceRepository.list_wallets(user_id)
        total_balance = sum(w["balance"] for w in wallets)
        return {
            "wallets": wallets,
            "total_balance": total_balance,
            "wallet_count": len(wallets),
        }

    @staticmethod
    async def _dispatch_budget_alert(alert: dict):
        # Fetch category name from category-service if category_id exists
        category_name = "Tổng chi tiêu toàn hệ thống"
        client = get_http_client()
        if alert.get("category_id"):
            try:
                resp = await client.get(
                    f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/{alert['category_id']}",
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                    timeout=3.0,
                )
                if resp.status_code == 200:
                    cat_data = resp.json().get("data", {})
                    category_name = cat_data.get("name", "Danh mục")
            except Exception:
                pass

        payload = {
            "user_id": alert["user_id"],
            "budget_id": alert["budget_id"],
            "category_name": category_name,
            "threshold": alert["threshold"],
            "current_spent": alert["current_spent"],
            "amount_limit": alert["amount_limit"],
            "percentage": alert["percentage"],
        }

        await client.post(
            f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/budget-alert",
            json=payload,
            headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            timeout=4.0,
        )

    @staticmethod
    async def execute_due_recurring(user_id: Optional[str] = None) -> dict:
        today = datetime.date.today()
        executed_count, alerts = await FinanceRepository.execute_due_recurring_atomic(user_id=user_id)
        for alert in alerts:
            try:
                await FinanceService._dispatch_budget_alert(alert)
            except Exception as e:
                logger.warning(f"Failed to dispatch budget alert to notification-service: {e}")

        return {"executed_count": executed_count, "date": str(today)}

    @staticmethod
    async def sync_bank_transaction(payload: dict) -> dict:
        tx, alerts, created_new = await FinanceRepository.sync_bank_transaction_atomic(payload)
        if created_new:
            for alert in alerts:
                try:
                    await FinanceService._dispatch_budget_alert(alert)
                except Exception as e:
                    logger.warning(f"Failed to dispatch budget alert to notification-service: {e}")
        return {"transaction": tx, "created": created_new}
