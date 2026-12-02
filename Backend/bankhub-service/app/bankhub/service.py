import uuid
import asyncio
import datetime
import logging
from typing import Optional, Dict, Any, List
from decimal import Decimal
import httpx

from app.core.config import settings
from app.core.errors import AppError
from app.bankhub.repository import BankHubRepository
from app.bankhub.sepay_client import sepay_client
from app.bankhub.categorizer import suggest_category_id

logger = logging.getLogger("bankhub-service.service")
_sync_locks: Dict[str, asyncio.Lock] = {}
_internal_client: Optional[httpx.AsyncClient] = None


def _get_sync_lock(connection_id: str) -> asyncio.Lock:
    lock = _sync_locks.get(connection_id)
    if lock is None:
        lock = asyncio.Lock()
        _sync_locks[connection_id] = lock
    return lock


def _get_internal_client() -> httpx.AsyncClient:
    global _internal_client
    if _internal_client is None or _internal_client.is_closed:
        _internal_client = httpx.AsyncClient(
            timeout=httpx.Timeout(12.0, connect=3.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _internal_client


async def close_internal_client() -> None:
    global _internal_client
    if _internal_client is not None and not _internal_client.is_closed:
        await _internal_client.aclose()
        _internal_client = None


def mask_account_number(acc: str) -> str:
    acc = (acc or "").strip()
    if len(acc) <= 4:
        return acc
    return f"****{acc[-4:]}"


def _parse_tx_datetime(val: Any) -> str:
    if isinstance(val, datetime.datetime):
        return val.isoformat()
    if isinstance(val, str) and val.strip():
        s = val.strip().replace("T", " ")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.datetime.strptime(s[:19], fmt).isoformat()
            except ValueError:
                continue
        try:
            return datetime.datetime.fromisoformat(val.strip().replace("Z", "+00:00")).replace(tzinfo=None).isoformat()
        except ValueError:
            pass
    return datetime.datetime.now().isoformat()


class BankHubService:
    @staticmethod
    async def ensure_company(user_id: str, email: str = "") -> Dict[str, Any]:
        existing = await BankHubRepository.get_company_by_user(user_id)
        if existing and not str(existing.get("company_xid", "")).startswith("mock-co-"):
            return existing

        full_name = email or f"FinPulse User {user_id[:8]}"
        res = await sepay_client.create_company(full_name=full_name)
        company_xid = res.get("xid") or res.get("company_xid")
        if not company_xid:
            raise AppError("SEPAY_INVALID_RESPONSE", "SePay không trả về company_xid", status_code=502)
        status = res.get("status", "Active")

        return await BankHubRepository.upsert_company(user_id, company_xid, full_name, status)

    @staticmethod
    async def create_link_session(
        user_id: str,
        email: str,
        purpose: str = "LINK_BANK_ACCOUNT",
        target_wallet_id: Optional[str] = None,
        connection_id: Optional[str] = None,
        redirect_uri: Optional[str] = None,
    ) -> Dict[str, Any]:
        company = await BankHubService.ensure_company(user_id, email)
        company_xid = company["company_xid"]
        target_bank_xid: Optional[str] = None

        if purpose in ("UNLINK_BANK_ACCOUNT", "REACTIVATE_BANK_ACCOUNT"):
            if not connection_id:
                raise AppError("CONNECTION_REQUIRED", "Cần connection_id cho thao tác này", status_code=400)
            conn = await BankHubRepository.get_connection(connection_id, user_id)
            if not conn:
                raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy kết nối ngân hàng", status_code=404)
            target_bank_xid = conn["bank_account_xid"]

        session_id = str(uuid.uuid4())
        effective_redirect = redirect_uri or settings.SEPAY_REDIRECT_URI

        res = await sepay_client.create_link_token(
            company_xid=company_xid,
            purpose=purpose,
            redirect_uri=effective_redirect,
            bank_account_xid=target_bank_xid,
        )
        link_token = res.get("link_token") or res.get("xid")
        hosted_link_url = res.get("hosted_link_url")
        expires_at = datetime.datetime.now() + datetime.timedelta(minutes=30)
        if not hosted_link_url:
            raise AppError("SEPAY_INVALID_RESPONSE", "SePay không trả về hosted_link_url", status_code=502)

        session = await BankHubRepository.create_link_session(
            session_id=session_id,
            user_id=user_id,
            company_xid=company_xid,
            purpose=purpose,
            target_wallet_id=target_wallet_id,
            target_bank_account_xid=target_bank_xid,
            link_token=link_token,
            hosted_link_url=hosted_link_url,
            redirect_uri=effective_redirect,
            expires_at=expires_at,
        )
        return {
            **session,
            "mode": f"SEPAY_{settings.SEPAY_ENV.upper()}",
        }

    @staticmethod
    async def _link_wallet_in_finance(
        user_id: str,
        external_account_id: str,
        bank_brand: str,
        account_masked: str,
        account_holder_name: Optional[str] = None,
        target_wallet_id: Optional[str] = None,
        initial_balance: Decimal = Decimal(0),
    ) -> Dict[str, Any]:
        payload = {
            "user_id": user_id,
            "external_account_id": external_account_id,
            "bank_brand": bank_brand,
            "account_number_masked": account_masked,
            "account_holder_name": account_holder_name,
            "wallet_id": target_wallet_id,
            "initial_balance": float(initial_balance),
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{settings.FINANCE_SERVICE_URL.rstrip('/')}/api/finance/internal/wallets/link-bank",
                json=payload,
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            )
            if resp.status_code >= 400:
                logger.error(f"finance-core link-bank failed ({resp.status_code}): {resp.text}")
                raise AppError("FINANCE_LINK_FAILED", "Không thể tạo/liên kết ví trong finance-core-service", status_code=502)
            return resp.json().get("data") or {}

    @staticmethod
    async def _update_wallet_sync_status(user_id: str, external_account_id: str, sync_status: str):
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.put(
                    f"{settings.FINANCE_SERVICE_URL.rstrip('/')}/api/finance/internal/wallets/sync-status",
                    json={
                        "user_id": user_id,
                        "external_account_id": external_account_id,
                        "sync_status": sync_status,
                        "last_synced_at": datetime.datetime.now().isoformat(),
                    },
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
        except Exception as e:
            logger.warning(f"Failed updating wallet sync_status in finance-core-service: {e}")

    @staticmethod
    async def _notify_bank_event(user_id: str, event: str, title: str, content: str, data: Optional[dict] = None):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    f"{settings.NOTIFICATION_SERVICE_URL.rstrip('/')}/api/notifications/internal/bank-event",
                    json={
                        "user_id": user_id,
                        "event": event,
                        "title": title,
                        "content": content,
                        "data": data or {},
                    },
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
        except Exception as e:
            logger.warning(f"Failed pushing bank notification: {e}")

    @staticmethod
    async def complete_bank_account_linked(
        user_id: str,
        company_xid: str,
        bank_account_xid: str,
        bank_brand: str,
        account_number: str,
        account_holder_name: Optional[str] = None,
        target_wallet_id: Optional[str] = None,
        initial_balance: Decimal = Decimal(0),
    ) -> Dict[str, Any]:
        masked = mask_account_number(account_number)
        wallet = await BankHubService._link_wallet_in_finance(
            user_id=user_id,
            external_account_id=bank_account_xid,
            bank_brand=bank_brand,
            account_masked=masked,
            account_holder_name=account_holder_name,
            target_wallet_id=target_wallet_id,
            initial_balance=initial_balance,
        )
        conn = await BankHubRepository.upsert_connection(
            user_id=user_id,
            company_xid=company_xid,
            bank_account_xid=bank_account_xid,
            wallet_id=wallet.get("wallet_id"),
            bank_brand=bank_brand,
            account_number=account_number,
            account_number_masked=masked,
            account_holder_name=account_holder_name,
            status="CONNECTED",
        )
        await BankHubService._notify_bank_event(
            user_id=user_id,
            event="BANK_ACCOUNT_LINKED",
            title=f"Liên kết thành công {bank_brand} ({masked})",
            content=f"Tài khoản {bank_brand} {masked} đã được kết nối qua SePay Bank Hub và sẵn sàng đồng bộ giao dịch tự động.",
            data={"connection_id": conn["connection_id"], "wallet_id": wallet.get("wallet_id")},
        )
        return {"connection": conn, "wallet": wallet}

    @staticmethod
    async def refresh_connections_from_sepay(user_id: str) -> List[Dict[str, Any]]:
        company = await BankHubRepository.get_company_by_user(user_id)
        if not company:
            return []

        accounts = await sepay_client.list_bank_accounts(company["company_xid"])
        pending = await BankHubRepository.get_latest_pending_session(company["company_xid"], "LINK_BANK_ACCOUNT")
        target_wallet_id = pending["target_wallet_id"] if pending else None

        seen_xids = set()
        for idx, acc in enumerate(accounts):
            xid = acc.get("xid") or acc.get("bank_account_xid") or acc.get("id")
            if not xid:
                continue
            xid_str = str(xid)
            seen_xids.add(xid_str)
            existing = await BankHubRepository.find_connection_by_xid(xid_str)
            if "active" in acc:
                is_active = str(acc.get("active")).lower() in ("1", "true")
                mapped_status = "CONNECTED" if is_active else "INACTIVE"
            else:
                status_raw = str(acc.get("status", "Active")).upper()
                mapped_status = "CONNECTED" if status_raw in ("ACTIVE", "CONNECTED") else (
                    "UNLINKED" if "UNLINK" in status_raw else "INACTIVE"
                )
            if (not existing or existing["status"] != "CONNECTED") and mapped_status == "CONNECTED":
                bank_info = acc.get("bank") if isinstance(acc.get("bank"), dict) else {}
                bank_brand = (
                    acc.get("brand_name")
                    or bank_info.get("short_name")
                    or acc.get("bank_code")
                    or acc.get("bank_brand")
                    or acc.get("bank_short_name")
                    or "Ngân hàng"
                )
                try:
                    init_bal = Decimal(str(acc.get("accumulated") or 0))
                except Exception:
                    init_bal = Decimal(0)
                await BankHubService.complete_bank_account_linked(
                    user_id=user_id,
                    company_xid=company["company_xid"],
                    bank_account_xid=xid_str,
                    bank_brand=bank_brand,
                    account_number=str(acc.get("account_number") or "0000"),
                    account_holder_name=acc.get("account_holder_name"),
                    target_wallet_id=(existing.get("wallet_id") if existing else None) or (target_wallet_id if idx == 0 else None),
                    initial_balance=init_bal,
                )
            elif existing and existing["status"] != mapped_status:
                await BankHubRepository.update_connection_status(xid_str, mapped_status)
                await BankHubService._update_wallet_sync_status(user_id, xid_str, mapped_status)

        # Any previously linked account no longer returned by SePay was unlinked
        local_conns = await BankHubRepository.list_connections(user_id)
        for lc in local_conns:
            if lc["status"] != "UNLINKED" and lc["bank_account_xid"] not in seen_xids:
                await BankHubRepository.update_connection_status(lc["bank_account_xid"], "UNLINKED")
                await BankHubService._update_wallet_sync_status(user_id, lc["bank_account_xid"], "UNLINKED")

        if pending and accounts:
            await BankHubRepository.mark_session_completed(pending["session_id"])

        return await BankHubRepository.list_connections(user_id)

    @staticmethod
    async def handle_bankhub_event_webhook(payload: dict) -> dict:
        event_type = payload.get("event", "UNKNOWN")
        event_xid = payload.get("xid")
        if event_xid and await BankHubRepository.has_processed_webhook_event(str(event_xid)):
            return {"status": "duplicate_ignored", "event": event_type, "xid": event_xid}

        log_id = await BankHubRepository.log_webhook(event_xid, event_type, payload)

        try:
            meta = payload.get("metadata") or {}
            company_xid = meta.get("company_xid")
            bank_account_xid = meta.get("bank_account_xid")

            if event_type == "BANK_ACCOUNT_LINKED" and company_xid and bank_account_xid:
                user_id = await BankHubRepository.get_user_by_company_xid(company_xid)
                if not user_id:
                    await BankHubRepository.update_webhook_log(log_id, "IGNORED", "Unknown company_xid")
                    return {"status": "ignored"}

                pending = await BankHubRepository.get_latest_pending_session(company_xid, "LINK_BANK_ACCOUNT")
                target_wallet_id = pending["target_wallet_id"] if pending else None

                await BankHubService.complete_bank_account_linked(
                    user_id=user_id,
                    company_xid=company_xid,
                    bank_account_xid=bank_account_xid,
                    bank_brand=meta.get("bank_brand") or "Ngân hàng",
                    account_number=str(meta.get("account_number") or "0000"),
                    account_holder_name=meta.get("account_holder_name"),
                    target_wallet_id=target_wallet_id,
                )
                if pending:
                    await BankHubRepository.mark_session_completed(pending["session_id"])

            elif event_type in ("BANK_ACCOUNT_UNLINKED", "BANK_ACCOUNT_INACTIVATED", "BANK_ACCOUNT_REACTIVATED") and bank_account_xid:
                new_status = (
                    "UNLINKED"
                    if event_type == "BANK_ACCOUNT_UNLINKED"
                    else ("CONNECTED" if event_type == "BANK_ACCOUNT_REACTIVATED" else "INACTIVE")
                )
                conn = await BankHubRepository.find_connection_by_xid(bank_account_xid)
                if conn:
                    await BankHubRepository.update_connection_status(bank_account_xid, new_status)
                    await BankHubService._update_wallet_sync_status(conn["user_id"], bank_account_xid, new_status)
                    await BankHubService._notify_bank_event(
                        user_id=conn["user_id"],
                        event=event_type,
                        title=f"Cập nhật liên kết {conn['bank_brand']}",
                        content=f"Tài khoản {conn['bank_brand']} ({conn['account_number_masked']}) đã chuyển trạng thái: {new_status}.",
                        data={"connection_id": conn["connection_id"], "status": new_status},
                    )

            await BankHubRepository.update_webhook_log(log_id, "PROCESSED")
            return {"status": "processed", "event": event_type}
        except Exception as e:
            logger.exception("Error processing BankHub event webhook")
            await BankHubRepository.update_webhook_log(log_id, "FAILED", str(e))
            raise

    @staticmethod
    async def _forward_tx_to_finance(conn: Dict[str, Any], raw_tx: Dict[str, Any]) -> Dict[str, Any]:
        tx_id = str(
            raw_tx.get("transaction_id")
            or raw_tx.get("xid")
            or raw_tx.get("id")
            or raw_tx.get("reference_number")
            or raw_tx.get("referenceCode")
            or raw_tx.get("reference_code")
            or uuid.uuid4()
        )
        transfer_raw = str(raw_tx.get("transferType") or raw_tx.get("transfer_type") or "in").lower()
        trans_type = "INCOME" if transfer_raw in ("in", "credit") else "EXPENSE"

        amount_val = (
            raw_tx.get("transferAmount")
            or raw_tx.get("amount")
            or (raw_tx.get("amount_in") if trans_type == "INCOME" else raw_tx.get("amount_out"))
            or 0
        )
        amount = float(amount_val)
        if amount <= 0:
            return {"created": False, "reason": "non_positive_amount"}

        content = (
            raw_tx.get("transaction_content")
            or raw_tx.get("content")
            or raw_tx.get("description")
            or f"Giao dịch {conn['bank_brand']}"
        ).strip()
        tx_date_iso = _parse_tx_datetime(raw_tx.get("transactionDate") or raw_tx.get("transaction_date"))
        category_id = suggest_category_id(trans_type, content)
        ref_code = raw_tx.get("reference_number") or raw_tx.get("referenceCode") or raw_tx.get("reference_code")
        note = f"[{conn['bank_brand']}] {content}" + (f" (Ref: {ref_code})" if ref_code else "")

        sync_payload = {
            "user_id": conn["user_id"],
            "external_account_id": conn["bank_account_xid"],
            "external_tx_id": tx_id,
            "amount": amount,
            "type": trans_type,
            "transaction_date": tx_date_iso,
            "category_id": category_id,
            "note": note,
            "raw_data": raw_tx,
        }

        client = _get_internal_client()
        resp = await client.post(
            f"{settings.FINANCE_SERVICE_URL.rstrip('/')}/api/finance/internal/transactions/bank-sync",
            json=sync_payload,
            headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
        )
        if resp.status_code >= 400:
            logger.error(f"finance-core bank-sync failed ({resp.status_code}): {resp.text}")
            raise AppError("FINANCE_SYNC_FAILED", "Không thể ghi nhận giao dịch vào finance-core-service", status_code=502)
        result = resp.json().get("data") or {}

        if result.get("created"):
            sign = "+" if trans_type == "INCOME" else "-"
            await BankHubService._notify_bank_event(
                user_id=conn["user_id"],
                event="BANK_SYNC_TRANSACTION",
                title=f"Biến động số dư {conn['bank_brand']}: {sign}{amount:,.0f} VND",
                content=content,
                data={
                    "transaction_id": (result.get("transaction") or {}).get("transaction_id"),
                    "wallet_id": conn.get("wallet_id"),
                    "amount": amount,
                    "type": trans_type,
                },
            )
        return result

    @staticmethod
    async def handle_transaction_webhook(payload: dict) -> dict:
        tx_xid = str(payload.get("id") or payload.get("xid") or payload.get("referenceCode") or "")
        log_id = await BankHubRepository.log_webhook(tx_xid, "BALANCE_CHANGE_IPN", payload)

        try:
            conn = None
            if payload.get("bank_account_xid"):
                conn = await BankHubRepository.find_connection_by_xid(payload["bank_account_xid"])
            if not conn and payload.get("accountNumber"):
                conn = await BankHubRepository.find_connection_by_account_number(str(payload["accountNumber"]))
            if not conn and payload.get("account_number"):
                conn = await BankHubRepository.find_connection_by_account_number(str(payload["account_number"]))

            if not conn:
                await BankHubRepository.update_webhook_log(log_id, "IGNORED", "No matching connected bank account")
                return {"status": "ignored", "reason": "connection_not_found"}

            result = await BankHubService._forward_tx_to_finance(conn, payload)
            await BankHubRepository.update_last_tx_cursor(conn["connection_id"], datetime.datetime.now())
            await BankHubRepository.update_webhook_log(log_id, "PROCESSED")
            return {"status": "processed", "created": result.get("created", False)}
        except Exception as e:
            logger.exception("Error processing transaction IPN webhook")
            await BankHubRepository.update_webhook_log(log_id, "FAILED", str(e))
            raise

    @staticmethod
    async def sync_connection_transactions(connection_id: str, user_id: str) -> Dict[str, Any]:
        async with _get_sync_lock(connection_id):
            conn = await BankHubRepository.get_connection(connection_id, user_id)
            if not conn:
                raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy kết nối ngân hàng", status_code=404)
            if conn["status"] != "CONNECTED":
                raise AppError("CONNECTION_INACTIVE", "Kết nối ngân hàng hiện không ở trạng thái hoạt động", status_code=400)

            synced_count = 0
            skipped_count = 0

            from_date = conn["last_tx_cursor"].strftime("%Y-%m-%d") if conn.get("last_tx_cursor") else None
            txs = await sepay_client.list_transactions(
                company_xid=conn["company_xid"],
                bank_account_xid=conn["bank_account_xid"],
                from_date=from_date,
                limit=50,
            )
            for raw_tx in txs:
                res = await BankHubService._forward_tx_to_finance(conn, raw_tx)
                if res.get("created"):
                    synced_count += 1
                else:
                    skipped_count += 1

            now = datetime.datetime.now()
            await BankHubRepository.update_last_tx_cursor(connection_id, now)
            await BankHubService._update_wallet_sync_status(user_id, conn["bank_account_xid"], conn["status"])

            return {
                "connection_id": connection_id,
                "synced_count": synced_count,
                "skipped_count": skipped_count,
                "last_synced_at": now.isoformat(),
            }

    @staticmethod
    async def sync_all_active_connections() -> Dict[str, Any]:
        conns = await BankHubRepository.list_all_active_connections()
        sem = asyncio.Semaphore(10)

        async def _sync_one(c: Dict[str, Any]) -> int:
            async with sem:
                try:
                    res = await BankHubService.sync_connection_transactions(c["connection_id"], c["user_id"])
                    return int(res.get("synced_count", 0))
                except Exception as e:
                    logger.warning(f"Background sync failed for connection {c['connection_id']}: {e}")
                    return 0

        counts = await asyncio.gather(*(_sync_one(c) for c in conns))
        return {"connections_checked": len(conns), "synced_count": sum(counts)}

    @staticmethod
    async def trigger_sandbox_mock_transaction(
        user_id: str,
        connection_id: str,
        transfer_type: str,
        amount: float,
        content: str,
    ) -> Dict[str, Any]:
        if settings.SEPAY_ENV != "sandbox":
            raise AppError("SANDBOX_ONLY", "Chỉ hỗ trợ giả lập giao dịch ở môi trường SePay Sandbox", status_code=403)

        conn = await BankHubRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy kết nối ngân hàng", status_code=404)
        if conn["status"] != "CONNECTED":
            raise AppError("CONNECTION_INACTIVE", "Kết nối ngân hàng chưa ở trạng thái Đã kết nối", status_code=400)

        mock_res = await sepay_client.create_sandbox_mock_transaction(
            bank_account_xid=conn["bank_account_xid"],
            transfer_type=transfer_type,
            amount=amount,
            content=content,
        )
        sync_res = await BankHubService.sync_connection_transactions(connection_id, user_id)
        return {"mode": "SEPAY_SANDBOX", "sepay_response": mock_res, "sync": sync_res}
