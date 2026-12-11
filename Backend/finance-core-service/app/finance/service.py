import asyncio
import logging
import datetime
import calendar
from typing import Optional, Dict, Any, List
from app.finance.repository import FinanceRepository, get_http_client
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("finance-core-service.service")

class FinanceService:
    @staticmethod
    async def create_transaction(
        user_id: str,
        payload: dict,
        idempotency_key: Optional[str] = None,
        adjust_wallet_balance: bool = True,
    ) -> dict:
        transaction, alerts = await FinanceRepository.create_transaction_atomic(
            user_id,
            payload,
            idempotency_key=idempotency_key,
            adjust_wallet_balance=adjust_wallet_balance,
        )

        if transaction and transaction.get("attachment_id"):
            await FinanceService._link_attachment(
                transaction["attachment_id"], transaction["transaction_id"], user_id
            )

        # Dispatch alerts AFTER DB transaction committed (NFR-03: errors caught so response never fails)
        for alert in alerts:
            await FinanceService._safe_dispatch_budget_alert(alert)

        return transaction

    @staticmethod
    async def update_transaction(transaction_id: str, user_id: str, payload: dict) -> dict:
        transaction, alerts, removed_attachment_id = await FinanceRepository.update_transaction_atomic(
            transaction_id, user_id, payload
        )
        if not transaction:
            raise AppError("TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch hoặc không có quyền thao tác", status_code=404)

        if removed_attachment_id:
            await FinanceService._cleanup_attachment(removed_attachment_id, user_id)

        if transaction.get("attachment_id"):
            await FinanceService._link_attachment(
                transaction["attachment_id"], transaction["transaction_id"], user_id
            )

        for alert in alerts:
            await FinanceService._safe_dispatch_budget_alert(alert)

        return transaction

    @staticmethod
    async def delete_transaction(transaction_id: str, user_id: str):
        deleted, removed_attachment_id = await FinanceRepository.delete_transaction_atomic(transaction_id, user_id)
        if not deleted:
            raise AppError("TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch hoặc không có quyền thao tác", status_code=404)
        if removed_attachment_id:
            await FinanceService._cleanup_attachment(removed_attachment_id, user_id)

    @staticmethod
    async def _safe_dispatch_budget_alert(alert: dict):
        for attempt in range(2):
            try:
                await FinanceService._dispatch_budget_alert(alert)
                return
            except Exception as e:
                if attempt == 0:
                    await asyncio.sleep(0.3)
                else:
                    logger.warning(f"Failed to dispatch budget alert to notification-service: {e}")

    @staticmethod
    async def _link_attachment(attachment_id: str, transaction_id: str, user_id: str):
        try:
            client = get_http_client()
            await client.post(
                f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/{attachment_id}/link",
                json={"transaction_id": transaction_id, "user_id": user_id},
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
        except Exception as e:
            logger.warning(f"Failed to link attachment {attachment_id} -> tx {transaction_id}: {repr(e)}")

    @staticmethod
    async def _cleanup_attachment(attachment_id: str, user_id: str):
        try:
            client = get_http_client()
            await client.delete(
                f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/{attachment_id}",
                params={"user_id": user_id},
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=10.0,
            )
        except Exception as e:
            logger.warning(f"Failed to clean up orphan attachment {attachment_id}: {repr(e)}")

    @staticmethod
    async def create_transfer(
        user_id: str, payload: dict, idempotency_key: Optional[str] = None
    ) -> dict:
        vn_tz = datetime.timezone(datetime.timedelta(hours=7))
        trans_date = payload.get("transaction_date") or datetime.datetime.now(vn_tz).replace(tzinfo=None)
        amount = payload["amount"]
        return await FinanceRepository.create_transfer_atomic(
            user_id=user_id,
            from_wallet_id=payload["from_wallet_id"],
            to_wallet_id=payload["to_wallet_id"],
            amount=amount,
            note=payload.get("note", ""),
            trans_date=trans_date,
            idempotency_key=idempotency_key,
        )

    @staticmethod
    async def list_wallets_with_summary(user_id: str, include_archived: bool = False) -> dict:
        wallets = await FinanceRepository.list_wallets(user_id, include_archived=include_archived)
        active_wallets = [w for w in wallets if w.get("status") == "ACTIVE"]
        total_balance = sum(w["balance"] for w in active_wallets)
        return {
            "wallets": wallets,
            "total_balance": total_balance,
            "wallet_count": len(active_wallets),
        }

    @staticmethod
    async def archive_wallet_with_cascade(wallet_id: str, user_id: str, cascade_to_integration: bool = True) -> bool:
        archived_row = await FinanceRepository.archive_wallet(wallet_id, user_id)
        if not archived_row:
            return False
        if cascade_to_integration and (archived_row.get("linked_connection_id") or archived_row.get("linked_app_id")):
            try:
                client = get_http_client()
                await client.delete(
                    f"{settings.INTEGRATION_SERVICE_URL}/api/integrations/internal/connections/by-wallet/{wallet_id}",
                    params={"user_id": user_id},
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                    timeout=5.0,
                )
            except Exception as exc:
                logger.warning("Failed to cascade wallet deletion %s to integration-service: %s", wallet_id, exc)
        return True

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
            timeout=8.0,
        )

    @staticmethod
    async def create_budget(user_id: str, payload: dict) -> dict:
        budget, alerts = await FinanceRepository.create_budget(user_id, payload)
        for alert in alerts:
            await FinanceService._safe_dispatch_budget_alert(alert)
        return budget

    @staticmethod
    async def update_budget(budget_id: str, user_id: str, payload: dict) -> dict:
        budget, alerts = await FinanceRepository.update_budget(budget_id, user_id, payload)
        for alert in alerts:
            await FinanceService._safe_dispatch_budget_alert(alert)
        return budget

    @staticmethod
    async def _safe_notify_recurring_execution(meta: dict):
        try:
            client = get_http_client()
            cat_name = "Giao dịch định kỳ"
            if meta.get("category_id"):
                try:
                    r_cat = await client.get(
                        f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/{meta['category_id']}",
                        headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                        timeout=2.5,
                    )
                    if r_cat.status_code == 200:
                        cat_name = r_cat.json().get("data", {}).get("name") or cat_name
                except Exception as e:
                    logger.debug("Category lookup during recurring notify ignored: %s", e)
            is_income = meta.get("type") == "INCOME"
            amt_str = f"{int(round(float(meta.get('amount', 0)))):,}".replace(",", ".") + " ₫"
            sign = "+" if is_income else "-"
            label = meta.get("note") or cat_name
            wallet_name = meta.get("wallet_name") or "Ví mặc định"

            if meta.get("insufficient_balance"):
                title = f"⚠️ Tạm hoãn chi định kỳ: {label}"
                content = (
                    f"Khoản chi định kỳ -{amt_str} chưa thể tự động hạch toán vì số dư tại {wallet_name} không đủ. "
                    f"Hệ thống sẽ tự thực hiện lại ngay khi ví được nạp thêm số dư."
                )
            else:
                title = f"Đã tự động hạch toán: {label}"
                content = f"Khoản {'thu' if is_income else 'chi'} định kỳ {sign}{amt_str} đã được ghi nhận vào {wallet_name}."
                if meta.get("insufficient_partial"):
                    content += " (Một số kỳ tiếp theo đang tạm hoãn do số dư ví không còn đủ)."

            await client.post(
                f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/notify-user",
                json={
                    "user_id": meta["user_id"],
                    "type": "REMINDER",
                    "title": title,
                    "content": content,
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.5,
            )
        except Exception as e:
            logger.warning(f"Could not push recurring execution notification: {e}")

    @staticmethod
    async def execute_due_recurring(user_id: Optional[str] = None) -> dict:
        due_rules = await FinanceRepository.list_due_recurring_rules(user_id=user_id)
        executed_count = 0
        vn_tz = datetime.timezone(datetime.timedelta(hours=7))
        today = datetime.datetime.now(vn_tz).date()

        if not due_rules:
            return {"executed_count": 0, "date": str(today)}

        # Pre-fetch inter-service metadata OUTSIDE any DB transaction
        category_hierarchy = await FinanceRepository.fetch_category_hierarchy()
        threshold_cache: Dict[str, int] = {}

        for rule in due_rules:
            try:
                r_uid = rule["user_id"]
                if rule["type"] == "EXPENSE" and r_uid not in threshold_cache:
                    threshold_cache[r_uid] = await FinanceRepository.fetch_user_alert_threshold(r_uid)

                generated_cnt, alerts, meta = await FinanceRepository.execute_single_recurring_rule_atomic(
                    recurring_id=rule["recurring_id"],
                    category_hierarchy=category_hierarchy,
                    alert_threshold=threshold_cache.get(r_uid, 80),
                )
                if generated_cnt > 0:
                    executed_count += int(generated_cnt)
                    for alert in alerts:
                        await FinanceService._safe_dispatch_budget_alert(alert)
                if meta:
                    await FinanceService._safe_notify_recurring_execution(meta)
            except Exception as e:
                logger.warning(f"Failed executing recurring rule {rule.get('recurring_id')}: {e}")

        return {"executed_count": executed_count, "date": str(today)}
