import asyncio
import calendar
from collections import OrderedDict
import logging
import time
import uuid
import datetime
from typing import Optional, List, Dict, Any, Tuple
from decimal import Decimal
import aiomysql
import httpx
from app.core.database import db_pool
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("finance-core-service.repository")

_http_client: httpx.AsyncClient | None = None
_hierarchy_cache: tuple[float, Tuple[Dict[str, List[str]], Dict[str, str]]] | None = None
_threshold_cache: "OrderedDict[str, tuple[float, int]]" = OrderedDict()
_insufficient_recurring_notified: "OrderedDict[tuple[str, str], float]" = OrderedDict()
_CACHE_TTL_SEC = 5.0
_CACHE_MAX_USERS = 2000


def _get_all_descendants(root_id: str, children_map: Dict[str, List[str]]) -> List[str]:
    result: List[str] = [root_id]
    stack = list(children_map.get(root_id, []))
    seen = {root_id}
    while stack:
        cid = stack.pop()
        if cid in seen:
            continue
        seen.add(cid)
        result.append(cid)
        stack.extend(children_map.get(cid, []))
    return result


def _get_all_ancestors_and_self(cat_id: str, parent_map: Dict[str, str]) -> List[str]:
    result = [cat_id]
    cur = parent_map.get(cat_id)
    seen = {cat_id}
    while cur and cur not in seen:
        seen.add(cur)
        result.append(cur)
        cur = parent_map.get(cur)
    return result

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))


def _vn_now() -> datetime.datetime:
    return datetime.datetime.now(VN_TZ).replace(tzinfo=None)


def _vn_today() -> datetime.date:
    return datetime.datetime.now(VN_TZ).date()


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(6.0, connect=2.5),
            limits=httpx.Limits(max_connections=80, max_keepalive_connections=30, keepalive_expiry=60.0),
        )
    return _http_client


async def close_http_client():
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None

class FinanceRepository:
    @staticmethod
    async def _lock_wallets_ordered(
        cur,
        user_id: str,
        wallet_ids: List[Optional[str]],
        active_only: bool = False,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Acquire InnoDB row-level X-locks (FOR UPDATE) on PRIMARY KEY wallet_id in strictly
        ascending lexicographical order to eliminate AB-BA deadlocks across concurrent operations.
        """
        unique_sorted_ids = sorted({w for w in wallet_ids if w})
        locked: Dict[str, Dict[str, Any]] = {}
        for wid in unique_sorted_ids:
            if active_only:
                await cur.execute(
                    "SELECT * FROM wallets WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE' FOR UPDATE",
                    (wid, user_id),
                )
            else:
                await cur.execute(
                    "SELECT * FROM wallets WHERE wallet_id = %s AND user_id = %s FOR UPDATE",
                    (wid, user_id),
                )
            row = await cur.fetchone()
            if row:
                locked[wid] = row
        return locked

    # --- TRANSACTIONS ---
    @staticmethod
    async def get_transaction(transaction_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM transactions WHERE transaction_id = %s AND user_id = %s",
                    (transaction_id, user_id),
                )
                return await cur.fetchone()

    @staticmethod
    async def get_transaction_by_idempotency_key(
        user_id: str, idempotency_key: str
    ) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM transactions WHERE user_id = %s AND idempotency_key = %s",
                    (user_id, idempotency_key),
                )
                return await cur.fetchone()

    @staticmethod
    def _assert_idempotent_payload_matches(
        existing: Dict[str, Any],
        expected_type: str,
        expected_amount: Decimal,
        expected_wallet_id: Optional[str] = None,
        expected_to_wallet_id: Optional[str] = None,
        expected_category_id: Optional[str] = None,
    ) -> None:
        same_type = existing.get("type") == expected_type
        same_amount = Decimal(str(existing.get("amount", 0))) == Decimal(str(expected_amount))
        same_wallet = (expected_wallet_id is None) or (existing.get("wallet_id") == expected_wallet_id)
        same_to_wallet = (existing.get("to_wallet_id") or None) == (expected_to_wallet_id or None)
        same_category = (
            True
            if expected_type == "TRANSFER"
            else (existing.get("category_id") or None) == (expected_category_id or None)
        )
        if not (same_type and same_amount and same_wallet and same_to_wallet and same_category):
            raise AppError(
                "IDEMPOTENCY_KEY_CONFLICT",
                "Khóa Idempotency-Key này đã được sử dụng cho một yêu cầu giao dịch khác",
                status_code=409,
            )

    @staticmethod
    async def list_transactions(
        user_id: str,
        category_id: Optional[str] = None,
        wallet_id: Optional[str] = None,
        trans_type: Optional[str] = None,
        from_date: Optional[datetime.datetime] = None,
        to_date: Optional[datetime.datetime] = None,
        keyword: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Tuple[List[Dict[str, Any]], int]:
        where_clauses = ["user_id = %s", "status = 'COMPLETED'"]
        params: List[Any] = [user_id]

        if category_id:
            where_clauses.append("category_id = %s")
            params.append(category_id)
        if wallet_id:
            where_clauses.append("(wallet_id = %s OR to_wallet_id = %s)")
            params.extend([wallet_id, wallet_id])
        if trans_type:
            where_clauses.append("type = %s")
            params.append(trans_type)
        if from_date:
            where_clauses.append("transaction_date >= %s")
            params.append(from_date)
        if to_date:
            where_clauses.append("transaction_date <= %s")
            params.append(to_date)
        if keyword:
            where_clauses.append("note LIKE %s")
            params.append(f"%{keyword}%")

        where_sql = " AND ".join(where_clauses)
        offset = (page - 1) * limit

        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(f"SELECT COUNT(*) FROM transactions WHERE {where_sql}", tuple(params))
                total = (await cur.fetchone())[0]

            async with conn.cursor(aiomysql.DictCursor) as cur:
                sql = f"""
                    SELECT * FROM transactions 
                    WHERE {where_sql} 
                    ORDER BY transaction_date DESC, created_at DESC 
                    LIMIT %s OFFSET %s
                """
                await cur.execute(sql, tuple(params + [limit, offset]))
                items = await cur.fetchall()

        return items, total

    @staticmethod
    async def verify_category_ownership(user_id: str, category_id: Optional[str], expected_type: Optional[str] = None):
        if not category_id:
            return
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/{category_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
            if resp.status_code == 404:
                raise AppError("CATEGORY_NOT_FOUND", "Danh mục thu chi không tồn tại", status_code=404)
            if resp.status_code == 200:
                cat = resp.json().get("data") or {}
                owner = cat.get("user_id")
                if owner is not None and owner != user_id:
                    raise AppError("CATEGORY_FORBIDDEN", "Không có quyền sử dụng danh mục của người dùng khác", status_code=403)
                if expected_type and expected_type in ("INCOME", "EXPENSE") and cat.get("type") and cat.get("type") != expected_type:
                    raise AppError("CATEGORY_TYPE_MISMATCH", "Loại danh mục không khớp với loại giao dịch", status_code=400)
                return
            logger.warning("Category verification returned unexpected status %s for category %s", resp.status_code, category_id)
        except AppError:
            raise
        except Exception as e:
            # Graceful degradation under NFR-03: log warning for later audit reconciliation without blocking core ledger
            logger.warning("Category service unreachable during verify_category_ownership (%s): %s", category_id, e)

    @staticmethod
    async def verify_attachment_ownership(
        user_id: str,
        attachment_id: Optional[str],
        allow_transaction_id: Optional[str] = None,
    ):
        if not attachment_id:
            return
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/{attachment_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
        except Exception as e:
            logger.warning("Attachment verification network error for %s: %s", attachment_id, e)
            raise AppError(
                "ATTACHMENT_SERVICE_UNAVAILABLE",
                "Không thể xác minh quyền sở hữu tệp chứng từ lúc này, vui lòng thử lại",
                status_code=503,
            )

        if resp.status_code == 404:
            raise AppError("ATTACHMENT_NOT_FOUND", "Tệp chứng từ đính kèm không tồn tại", status_code=404)
        if resp.status_code != 200:
            raise AppError(
                "ATTACHMENT_SERVICE_UNAVAILABLE",
                "Không thể xác minh quyền sở hữu tệp chứng từ lúc này, vui lòng thử lại",
                status_code=503,
            )

        att = resp.json().get("data") or {}
        if att.get("user_id") != user_id:
            raise AppError("ATTACHMENT_FORBIDDEN", "Không có quyền đính kèm chứng từ của người dùng khác", status_code=403)
        bound_tx = att.get("transaction_id")
        if bound_tx and bound_tx != allow_transaction_id:
            raise AppError(
                "ATTACHMENT_ALREADY_LINKED",
                "Tệp chứng từ này đã được gắn vào một giao dịch khác",
                status_code=409,
            )

    @staticmethod
    async def create_transaction_atomic(
        user_id: str,
        payload: dict,
        idempotency_key: Optional[str] = None,
        adjust_wallet_balance: bool = True,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        transaction_id = str(uuid.uuid4())
        amount = Decimal(str(payload["amount"]))
        trans_type = payload["type"]
        category_id = None if trans_type == "TRANSFER" else payload.get("category_id")
        trans_date = payload.get("transaction_date") or _vn_now()
        wallet_id = payload.get("wallet_id")
        to_wallet_id = payload.get("to_wallet_id") if trans_type == "TRANSFER" else None
        attachment_id = None if trans_type == "TRANSFER" else payload.get("attachment_id")
        alerts_to_trigger = []

        if idempotency_key:
            existing_idem = await FinanceRepository.get_transaction_by_idempotency_key(user_id, idempotency_key)
            if existing_idem:
                FinanceRepository._assert_idempotent_payload_matches(
                    existing_idem,
                    expected_type=trans_type,
                    expected_amount=amount,
                    expected_wallet_id=wallet_id,
                    expected_to_wallet_id=to_wallet_id,
                    expected_category_id=category_id,
                )
                return existing_idem, []

        if trans_type == "TRANSFER":
            if not wallet_id or not to_wallet_id:
                raise AppError("INVALID_TRANSFER", "Vui lòng chọn đầy đủ ví nguồn và ví đích cho giao dịch chuyển tiền", status_code=400)
            if wallet_id == to_wallet_id:
                raise AppError("INVALID_TRANSFER", "Ví nguồn và ví đích không được trùng nhau", status_code=400)
        else:
            await asyncio.gather(
                FinanceRepository.verify_category_ownership(user_id, category_id, expected_type=trans_type),
                FinanceRepository.verify_attachment_ownership(user_id, attachment_id),
            )

        prefetched_hierarchy = None
        prefetched_threshold = None
        if trans_type == "EXPENSE":
            prefetched_hierarchy, prefetched_threshold = await asyncio.gather(
                FinanceRepository.fetch_category_hierarchy(),
                FinanceRepository.fetch_user_alert_threshold(user_id),
            )

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # If wallet_id not provided, assign user's default active wallet (auto-bootstrap if user has 0 wallets at all)
                    if not wallet_id:
                        await cur.execute(
                            "SELECT wallet_id FROM wallets WHERE user_id = %s AND status = 'ACTIVE' ORDER BY is_default DESC, created_at ASC LIMIT 1",
                            (user_id,),
                        )
                        def_w = await cur.fetchone()
                        if def_w:
                            wallet_id = def_w["wallet_id"]
                        else:
                            await cur.execute(
                                "SELECT COUNT(*) AS total_w FROM wallets WHERE user_id = %s",
                                (user_id,),
                            )
                            total_w = int((await cur.fetchone() or {}).get("total_w", 0))
                            if total_w == 0:
                                auto_wid = str(uuid.uuid4())
                                await cur.execute(
                                    """
                                    INSERT INTO wallets (
                                        wallet_id, user_id, name, wallet_type, balance,
                                        initial_balance, currency, icon, color, account_number, is_default, status
                                    ) VALUES (%s, %s, 'Ví tiền mặt', 'CASH', 0, 0, 'VND', 'Wallet', '#247A61', NULL, TRUE, 'ACTIVE')
                                    """,
                                    (auto_wid, user_id),
                                )
                                wallet_id = auto_wid
                            else:
                                raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví đang hoạt động để ghi nhận giao dịch", status_code=404)

                    # Lock involved wallets in deterministic ascending wallet_id order (prevents AB-BA deadlock)
                    locked = await FinanceRepository._lock_wallets_ordered(
                        cur, user_id, [wallet_id, to_wallet_id], active_only=True
                    )
                    src_wallet = locked.get(wallet_id)
                    if not src_wallet:
                        raise AppError("WALLET_NOT_FOUND", "Ví giao dịch không tồn tại, không thuộc quyền sở hữu hoặc đã lưu trữ", status_code=404)

                    if trans_type == "TRANSFER":
                        dst_wallet = locked.get(to_wallet_id)
                        if not dst_wallet:
                            raise AppError("WALLET_NOT_FOUND", "Ví đích không tồn tại, không thuộc quyền sở hữu hoặc đã lưu trữ", status_code=404)

                    if adjust_wallet_balance and trans_type in ("EXPENSE", "TRANSFER"):
                        if Decimal(str(src_wallet["balance"])) < amount:
                            raise AppError(
                                "INSUFFICIENT_BALANCE",
                                f"Số dư ví '{src_wallet['name']}' không đủ để thực hiện giao dịch này",
                                status_code=400,
                            )

                    # 1. Insert Transaction
                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            attachment_id, amount, type, transaction_date, note, recurring_id, idempotency_key
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            transaction_id,
                            user_id,
                            category_id,
                            wallet_id,
                            to_wallet_id,
                            attachment_id,
                            amount,
                            trans_type,
                            trans_date,
                            payload.get("note", ""),
                            payload.get("recurring_id"),
                            idempotency_key,
                        ),
                    )

                    # 2. Update Wallet Balance (skipped only for historical bank sync snapshots already reflected in live wallet balance)
                    if adjust_wallet_balance:
                        if trans_type == "INCOME":
                            await cur.execute(
                                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, wallet_id, user_id),
                            )
                        elif trans_type == "EXPENSE":
                            await cur.execute(
                                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, wallet_id, user_id),
                            )
                        elif trans_type == "TRANSFER":
                            await cur.execute(
                                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, wallet_id, user_id),
                            )
                            await cur.execute(
                                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, to_wallet_id, user_id),
                            )

                    # 3. In-DB Budget Recalculation if it is an EXPENSE
                    if trans_type == "EXPENSE":
                        alerts_to_trigger = await FinanceRepository._check_and_update_budgets_atomic(
                            conn,
                            user_id,
                            category_id,
                            trans_date,
                            hierarchy=prefetched_hierarchy,
                            alert_threshold=prefetched_threshold,
                        )

                await conn.commit()
            except aiomysql.IntegrityError as ie:
                await conn.rollback()
                if idempotency_key and ie.args and ie.args[0] == 1062:
                    existing_idem = await FinanceRepository.get_transaction_by_idempotency_key(user_id, idempotency_key)
                    if existing_idem:
                        FinanceRepository._assert_idempotent_payload_matches(
                            existing_idem,
                            expected_type=trans_type,
                            expected_amount=amount,
                            expected_wallet_id=payload.get("wallet_id"),
                            expected_to_wallet_id=to_wallet_id,
                            expected_category_id=category_id,
                        )
                        return existing_idem, []
                raise ie
            except Exception as e:
                await conn.rollback()
                raise e

        created = await FinanceRepository.get_transaction(transaction_id, user_id)
        return created, alerts_to_trigger

    @staticmethod
    async def update_transaction_atomic(
        transaction_id: str, user_id: str, payload: dict
    ) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], Optional[str]]:
        alerts_to_trigger = []
        removed_attachment_id: Optional[str] = None

        existing_preview = await FinanceRepository.get_transaction(transaction_id, user_id)
        if not existing_preview:
            return None, [], None

        preview_type = payload.get("type") if payload.get("type") is not None else existing_preview["type"]
        preview_cat = payload.get("category_id") if "category_id" in payload else existing_preview.get("category_id")
        is_adj_note = str(existing_preview.get("note") or "").startswith("[Điều chỉnh số dư]")

        if preview_type in ("INCOME", "EXPENSE"):
            if not preview_cat and not is_adj_note:
                raise AppError("CATEGORY_REQUIRED", "Vui lòng chọn danh mục thu chi hợp lệ", status_code=400)
            if preview_cat:
                await FinanceRepository.verify_category_ownership(
                    user_id, preview_cat, expected_type=preview_type
                )
        if "attachment_id" in payload and payload["attachment_id"]:
            await FinanceRepository.verify_attachment_ownership(
                user_id, payload["attachment_id"], allow_transaction_id=transaction_id
            )

        # Pre-fetch inter-service metadata OUTSIDE the DB transaction so row locks are never held during network I/O
        prefetched_hierarchy, prefetched_threshold = await asyncio.gather(
            FinanceRepository.fetch_category_hierarchy(),
            FinanceRepository.fetch_user_alert_threshold(user_id),
        )

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT * FROM transactions WHERE transaction_id = %s AND user_id = %s FOR UPDATE",
                        (transaction_id, user_id),
                    )
                    trans = await cur.fetchone()
                    if not trans:
                        await conn.rollback()
                        return None, [], None

                    old_type = trans["type"]
                    old_amount = Decimal(str(trans["amount"]))
                    old_wallet_id = trans["wallet_id"]
                    old_to_wallet_id = trans["to_wallet_id"]
                    old_attachment_id = trans.get("attachment_id")

                    # Compute new fields up front so all affected wallets are locked in deterministic order
                    new_type = payload.get("type") if payload.get("type") is not None else old_type
                    new_amount = Decimal(str(payload["amount"])) if "amount" in payload and payload["amount"] is not None else old_amount
                    new_wallet_id = payload["wallet_id"] if payload.get("wallet_id") is not None else old_wallet_id
                    new_to_wallet_id = payload["to_wallet_id"] if "to_wallet_id" in payload else old_to_wallet_id

                    if new_type != "TRANSFER":
                        new_to_wallet_id = None
                    else:
                        if not new_wallet_id or not new_to_wallet_id:
                            raise AppError("INVALID_TRANSFER", "Vui lòng chọn ví nguồn và ví đích", status_code=400)
                        if new_wallet_id == new_to_wallet_id:
                            raise AppError("INVALID_TRANSFER", "Ví nguồn và ví đích không được trùng nhau", status_code=400)

                    involved_wids = [old_wallet_id, old_to_wallet_id, new_wallet_id, new_to_wallet_id]
                    locked = await FinanceRepository._lock_wallets_ordered(
                        cur,
                        user_id,
                        involved_wids,
                    )
                    if new_wallet_id:
                        nw = locked.get(new_wallet_id)
                        if not nw or (new_wallet_id != old_wallet_id and nw.get("status") != "ACTIVE"):
                            raise AppError("WALLET_NOT_FOUND", "Ví nguồn không tồn tại hoặc đã lưu trữ", status_code=404)
                    if new_type == "TRANSFER" and new_to_wallet_id:
                        ntw = locked.get(new_to_wallet_id)
                        if not ntw or (new_to_wallet_id != old_to_wallet_id and ntw.get("status") != "ACTIVE"):
                            raise AppError("WALLET_NOT_FOUND", "Ví đích không tồn tại hoặc đã lưu trữ", status_code=404)

                    # Revert old balance
                    if old_type == "INCOME" and old_wallet_id:
                        await cur.execute(
                            "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                            (old_amount, old_wallet_id, user_id),
                        )
                    elif old_type == "EXPENSE" and old_wallet_id:
                        await cur.execute(
                            "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                            (old_amount, old_wallet_id, user_id),
                        )
                    elif old_type == "TRANSFER":
                        if old_wallet_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                                (old_amount, old_wallet_id, user_id),
                            )
                        if old_to_wallet_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                                (old_amount, old_to_wallet_id, user_id),
                            )

                    # Apply new balance
                    if new_type == "INCOME" and new_wallet_id:
                        await cur.execute(
                            "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                            (new_amount, new_wallet_id, user_id),
                        )
                    elif new_type == "EXPENSE" and new_wallet_id:
                        await cur.execute(
                            "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                            (new_amount, new_wallet_id, user_id),
                        )
                    elif new_type == "TRANSFER":
                        if new_wallet_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                                (new_amount, new_wallet_id, user_id),
                            )
                        if new_to_wallet_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                                (new_amount, new_to_wallet_id, user_id),
                            )

                    # Invariant check (BIZ-01): NO involved wallet may end up with negative balance after revert + apply!
                    unique_wids = sorted({w for w in involved_wids if w})
                    if unique_wids:
                        fmt_w = ",".join(["%s"] * len(unique_wids))
                        await cur.execute(
                            f"SELECT wallet_id, name, balance FROM wallets WHERE user_id = %s AND wallet_id IN ({fmt_w})",
                            tuple([user_id] + unique_wids),
                        )
                        for w_row in await cur.fetchall():
                            if Decimal(str(w_row["balance"])) < Decimal(0):
                                raise AppError(
                                    "INSUFFICIENT_BALANCE",
                                    f"Số dư ví '{w_row['name']}' không đủ để thực hiện thay đổi giao dịch này (số dư không được âm)",
                                    status_code=400,
                                )

                    effective_payload = dict(payload)
                    if new_type != "TRANSFER":
                        effective_payload["to_wallet_id"] = None
                    else:
                        effective_payload["category_id"] = None
                        effective_payload["attachment_id"] = None

                    if "attachment_id" in effective_payload and old_attachment_id and effective_payload["attachment_id"] != old_attachment_id:
                        removed_attachment_id = old_attachment_id

                    nullable_fields = {"attachment_id", "category_id", "to_wallet_id", "note"}
                    updates = []
                    params = []
                    for field in ["category_id", "wallet_id", "to_wallet_id", "attachment_id", "amount", "type", "transaction_date", "note"]:
                        if field in effective_payload and (effective_payload[field] is not None or field in nullable_fields):
                            updates.append(f"{field} = %s")
                            params.append(effective_payload[field])

                    if updates:
                        params.extend([transaction_id, user_id])
                        sql = f"UPDATE transactions SET {', '.join(updates)} WHERE transaction_id = %s AND user_id = %s"
                        await cur.execute(sql, tuple(params))

                    # Reconcile budgets for both old and new expense contexts (pure SQL, 0 network calls)
                    if old_type == "EXPENSE":
                        await FinanceRepository._reconcile_budget_alerts_atomic(
                            conn,
                            user_id,
                            trans["category_id"],
                            trans["transaction_date"],
                            hierarchy=prefetched_hierarchy,
                        )
                    final_cat = effective_payload.get("category_id") if "category_id" in effective_payload else trans["category_id"]
                    final_date = effective_payload.get("transaction_date") if effective_payload.get("transaction_date") is not None else trans["transaction_date"]
                    if new_type == "EXPENSE":
                        alerts_to_trigger = await FinanceRepository._check_and_update_budgets_atomic(
                            conn,
                            user_id,
                            final_cat,
                            final_date,
                            hierarchy=prefetched_hierarchy,
                            alert_threshold=prefetched_threshold,
                        )

                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

        updated = await FinanceRepository.get_transaction(transaction_id, user_id)
        return updated, alerts_to_trigger, removed_attachment_id

    @staticmethod
    async def delete_transaction_atomic(transaction_id: str, user_id: str) -> Tuple[bool, Optional[str]]:
        removed_attachment_id: Optional[str] = None
        prefetched_hierarchy = await FinanceRepository.fetch_category_hierarchy()

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT * FROM transactions WHERE transaction_id = %s AND user_id = %s FOR UPDATE",
                        (transaction_id, user_id),
                    )
                    trans = await cur.fetchone()
                    if not trans:
                        await conn.rollback()
                        return False, None

                    removed_attachment_id = trans.get("attachment_id")

                    # Revert wallet balance under deterministic lock order with non-negative balance guard (BIZ-01)
                    amount = Decimal(str(trans["amount"]))
                    w_id = trans.get("wallet_id")
                    to_w_id = trans.get("to_wallet_id")
                    t_type = trans["type"]

                    locked = await FinanceRepository._lock_wallets_ordered(cur, user_id, [w_id, to_w_id])

                    if t_type == "INCOME" and w_id:
                        src_w = locked.get(w_id)
                        if src_w and Decimal(str(src_w["balance"])) < amount:
                            raise AppError(
                                "INSUFFICIENT_BALANCE_TO_REVERT",
                                f"Không thể xóa khoản thu này vì số dư hiện tại của ví '{src_w['name']}' không đủ để hoàn trừ",
                                status_code=400,
                            )
                        await cur.execute(
                            "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                            (amount, w_id, user_id),
                        )
                    elif t_type == "EXPENSE" and w_id:
                        await cur.execute(
                            "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                            (amount, w_id, user_id),
                        )
                    elif t_type == "TRANSFER":
                        if to_w_id:
                            dst_w = locked.get(to_w_id)
                            if dst_w and Decimal(str(dst_w["balance"])) < amount:
                                raise AppError(
                                    "INSUFFICIENT_BALANCE_TO_REVERT",
                                    f"Không thể xóa giao dịch chuyển tiền này vì ví nhận '{dst_w['name']}' đã sử dụng số tiền đó (số dư sẽ bị âm)",
                                    status_code=400,
                                )
                            await cur.execute(
                                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, to_w_id, user_id),
                            )
                        if w_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, w_id, user_id),
                            )

                    await cur.execute("DELETE FROM transactions WHERE transaction_id = %s", (transaction_id,))

                    if t_type == "EXPENSE":
                        await FinanceRepository._reconcile_budget_alerts_atomic(
                            conn,
                            user_id,
                            trans.get("category_id"),
                            trans["transaction_date"],
                            hierarchy=prefetched_hierarchy,
                        )
                await conn.commit()
                return True, removed_attachment_id
            except Exception as e:
                await conn.rollback()
                raise e

    # --- CATEGORY HIERARCHY HELPER ---
    @staticmethod
    async def fetch_category_hierarchy() -> Tuple[Dict[str, List[str]], Dict[str, str]]:
        global _hierarchy_cache
        now = time.monotonic()
        if _hierarchy_cache is not None and (now - _hierarchy_cache[0]) < _CACHE_TTL_SEC:
            return _hierarchy_cache[1]

        children_map: Dict[str, List[str]] = {}
        parent_map: Dict[str, str] = {}
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/all/list",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                for item in items:
                    cid = item["category_id"]
                    pid = item.get("parent_id")
                    if pid:
                        parent_map[cid] = pid
                        if pid not in children_map:
                            children_map[pid] = []
                        children_map[pid].append(cid)
                _hierarchy_cache = (now, (children_map, parent_map))
                return children_map, parent_map
        except Exception:
            pass
        # Stale-while-error fallback: preserve last known category hierarchy rather than silently breaking parent-child budget rollup
        if _hierarchy_cache is not None:
            return _hierarchy_cache[1]
        return children_map, parent_map

    @staticmethod
    async def _get_spent_for_cats(
        cur, user_id: str, category_ids: List[str], start_date: Any, end_date: Any
    ) -> Decimal:
        if category_ids:
            fmt = ",".join(["%s"] * len(category_ids))
            sql = f"""
            SELECT COALESCE(SUM(amount), 0) as total_spent 
            FROM transactions 
            WHERE user_id = %s AND category_id IN ({fmt}) AND type = 'EXPENSE' AND status = 'COMPLETED'
              AND (note IS NULL OR note NOT LIKE '[Điều chỉnh số dư]%%')
              AND transaction_date >= %s AND transaction_date <= %s
            """
            params = [user_id] + list(category_ids) + [f"{start_date} 00:00:00", f"{end_date} 23:59:59"]
            await cur.execute(sql, tuple(params))
        else:
            await cur.execute(
                """
                SELECT COALESCE(SUM(amount), 0) as total_spent 
                FROM transactions 
                WHERE user_id = %s AND type = 'EXPENSE' AND status = 'COMPLETED'
                  AND (note IS NULL OR note NOT LIKE '[Điều chỉnh số dư]%%')
                  AND transaction_date >= %s AND transaction_date <= %s
                """,
                (user_id, f"{start_date} 00:00:00", f"{end_date} 23:59:59"),
            )
        row = await cur.fetchone()
        return Decimal(str(row["total_spent"]))

    # --- BUDGETS ---
    @staticmethod
    def _budget_today() -> datetime.date:
        return datetime.datetime.now(VN_TZ).date()

    @staticmethod
    def _budget_date(value: Any) -> datetime.date:
        if isinstance(value, datetime.datetime):
            if value.tzinfo is not None:
                value = value.astimezone(VN_TZ)
            return value.date()
        if isinstance(value, datetime.date):
            return value
        if isinstance(value, str):
            return datetime.date.fromisoformat(value[:10])
        raise TypeError("Budget date must be a date or datetime")

    @staticmethod
    def get_budget_period_dates(
        period: str, reference_date: datetime.date
    ) -> Tuple[datetime.date, datetime.date]:
        reference_date = FinanceRepository._budget_date(reference_date)

        if period == "WEEK":
            start_date = reference_date - datetime.timedelta(days=reference_date.weekday())
            return start_date, start_date + datetime.timedelta(days=6)
        if period == "MONTH":
            start_date = reference_date.replace(day=1)
            if reference_date.month == 12:
                next_month = reference_date.replace(year=reference_date.year + 1, month=1, day=1)
            else:
                next_month = reference_date.replace(month=reference_date.month + 1, day=1)
            return start_date, next_month - datetime.timedelta(days=1)
        if period == "YEAR":
            return (
                reference_date.replace(month=1, day=1),
                reference_date.replace(month=12, day=31),
            )
        raise ValueError(f"Unsupported budget period: {period}")

    @staticmethod
    def get_calendar_month_dates(
        year: int, month: int
    ) -> Tuple[datetime.date, datetime.date]:
        start_date = datetime.date(year, month, 1)
        end_date = datetime.date(year, month, calendar.monthrange(year, month)[1])
        return start_date, end_date

    @staticmethod
    async def _ensure_budget_cycle(
        cur,
        budget: Dict[str, Any],
        reference_date: datetime.date,
        for_update: bool = True,
    ) -> Dict[str, Any]:
        start_date, end_date = FinanceRepository.get_budget_period_dates(
            budget["period"], reference_date
        )
        await cur.execute(
            """
            INSERT INTO budget_cycles (
                cycle_id, budget_id, user_id, category_id, amount_limit, period, start_date, end_date
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE cycle_id = budget_cycles.cycle_id
            """,
            (
                str(uuid.uuid4()),
                budget["budget_id"],
                budget["user_id"],
                budget.get("category_id"),
                budget["amount_limit"],
                budget["period"],
                start_date,
                end_date,
            ),
        )
        lock_clause = " FOR UPDATE" if for_update else ""
        await cur.execute(
            f"""
            SELECT * FROM budget_cycles
            WHERE budget_id = %s AND period = %s AND start_date = %s{lock_clause}
            """,
            (budget["budget_id"], budget["period"], start_date),
        )
        cycle = await cur.fetchone()
        if not cycle:
            raise RuntimeError("Unable to create or load the current budget cycle")
        return cycle

    @staticmethod
    async def fetch_user_alert_threshold(user_id: str) -> int:
        now = time.monotonic()
        cached = _threshold_cache.get(user_id)
        if cached is not None and (now - cached[0]) < _CACHE_TTL_SEC:
            _threshold_cache.move_to_end(user_id)
            return cached[1]
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/preferences/{user_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=2.0,
            )
            if resp.status_code == 200:
                val = resp.json().get("data", {}).get("alert_threshold")
                if isinstance(val, int) and 1 <= val <= 100:
                    if user_id in _threshold_cache:
                        _threshold_cache.move_to_end(user_id)
                    _threshold_cache[user_id] = (now, val)
                    while len(_threshold_cache) > _CACHE_MAX_USERS:
                        _threshold_cache.popitem(last=False)
                    return val
        except Exception as e:
            logger.debug("Could not fetch alert threshold for %s: %s", user_id, e)
        return 80

    @staticmethod
    async def _reconcile_single_cycle_alerts_atomic(
        cur,
        cycle: Dict[str, Any],
        children_map: Dict[str, List[str]],
    ):
        b_cat = cycle["category_id"]
        family_cat_ids = _get_all_descendants(b_cat, children_map) if b_cat else []
        spent = await FinanceRepository._get_spent_for_cats(
            cur, cycle["user_id"], family_cat_ids, cycle["start_date"], cycle["end_date"]
        )
        limit = Decimal(str(cycle["amount_limit"]))
        pct = float((spent / limit) * 100) if limit > 0 else 0.0
        await cur.execute(
            "DELETE FROM budget_alerts WHERE budget_id = %s AND period_start = %s AND threshold_percent > %s",
            (cycle["budget_id"], cycle["start_date"], int(pct)),
        )
        await cur.execute(
            """
            UPDATE budget_cycles
            SET alert_threshold_80 = CASE WHEN %s < 80 THEN FALSE ELSE alert_threshold_80 END,
                alert_threshold_90 = CASE WHEN %s < 90 THEN FALSE ELSE alert_threshold_90 END,
                alert_threshold_100 = CASE WHEN %s < 100 THEN FALSE ELSE alert_threshold_100 END
            WHERE cycle_id = %s
            """,
            (pct, pct, pct, cycle["cycle_id"]),
        )

    @staticmethod
    async def _reconcile_budget_alerts_atomic(
        conn,
        user_id: str,
        category_id: Optional[str],
        trans_date: Any,
        hierarchy: Optional[Tuple[Dict[str, List[str]], Dict[str, str]]] = None,
    ):
        """Remove triggered alert markers whose threshold is now above actual spending percentage."""
        transaction_date = FinanceRepository._budget_date(trans_date)
        today = FinanceRepository._budget_today()
        children_map, parent_map = (
            hierarchy if hierarchy is not None else await FinanceRepository.fetch_category_hierarchy()
        )
        related_cat_ids = _get_all_ancestors_and_self(category_id, parent_map) if category_id else []

        async with conn.cursor(aiomysql.DictCursor) as cur:
            if related_cat_ids:
                fmt = ",".join(["%s"] * len(related_cat_ids))
                sql = f"""
                SELECT * FROM budgets 
                WHERE user_id = %s AND is_active = TRUE
                  AND (category_id IN ({fmt}) OR category_id IS NULL)
                FOR UPDATE
                """
                params = [user_id] + related_cat_ids
            else:
                sql = """
                SELECT * FROM budgets 
                WHERE user_id = %s AND is_active = TRUE
                  AND category_id IS NULL
                FOR UPDATE
                """
                params = [user_id]
            await cur.execute(sql, tuple(params))
            budgets = await cur.fetchall()

            for b in budgets:
                current_start, _ = FinanceRepository.get_budget_period_dates(b["period"], today)
                tx_start, _ = FinanceRepository.get_budget_period_dates(b["period"], transaction_date)
                if tx_start != current_start:
                    continue
                cycle = await FinanceRepository._ensure_budget_cycle(cur, b, today, for_update=True)
                await FinanceRepository._reconcile_single_cycle_alerts_atomic(cur, cycle, children_map)

    @staticmethod
    async def _check_and_update_budgets_atomic(
        conn,
        user_id: str,
        category_id: Optional[str],
        trans_date: Any,
        hierarchy: Optional[Tuple[Dict[str, List[str]], Dict[str, str]]] = None,
        alert_threshold: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        alerts = []
        transaction_date = FinanceRepository._budget_date(trans_date)
        today = FinanceRepository._budget_today()

        if hierarchy is not None:
            children_map, parent_map = hierarchy
        else:
            children_map, parent_map = await FinanceRepository.fetch_category_hierarchy()
        if alert_threshold is None:
            alert_threshold = await FinanceRepository.fetch_user_alert_threshold(user_id)
        related_cat_ids = _get_all_ancestors_and_self(category_id, parent_map) if category_id else []

        async with conn.cursor(aiomysql.DictCursor) as cur:
            if related_cat_ids:
                fmt = ",".join(["%s"] * len(related_cat_ids))
                sql = f"""
                SELECT * FROM budgets 
                WHERE user_id = %s AND is_active = TRUE
                  AND (category_id IN ({fmt}) OR category_id IS NULL)
                FOR UPDATE
                """
                params = [user_id] + related_cat_ids
            else:
                sql = """
                SELECT * FROM budgets 
                WHERE user_id = %s AND is_active = TRUE
                  AND category_id IS NULL
                FOR UPDATE
                """
                params = [user_id]
            await cur.execute(sql, tuple(params))
            budgets = await cur.fetchall()

            for b in budgets:
                current_start, _ = FinanceRepository.get_budget_period_dates(b["period"], today)
                transaction_start, _ = FinanceRepository.get_budget_period_dates(b["period"], transaction_date)
                if transaction_start != current_start:
                    continue

                cycle = await FinanceRepository._ensure_budget_cycle(cur, b, today, for_update=True)
                b_cat = cycle["category_id"]
                family_cat_ids = _get_all_descendants(b_cat, children_map) if b_cat else []
                spent = await FinanceRepository._get_spent_for_cats(
                    cur, user_id, family_cat_ids, cycle["start_date"], cycle["end_date"]
                )

                limit = Decimal(str(cycle["amount_limit"]))
                pct = float((spent / limit) * 100) if limit > 0 else 0.0

                await cur.execute(
                    "SELECT threshold_percent FROM budget_alerts WHERE budget_id = %s AND period_start = %s",
                    (b["budget_id"], cycle["start_date"]),
                )
                triggered = {r["threshold_percent"] for r in await cur.fetchall()}

                candidate_thresholds = sorted(
                    {alert_threshold, *([90] if alert_threshold < 90 else []), *([100] if alert_threshold < 100 else [])}
                )

                highest_new_threshold = None
                for th in candidate_thresholds:
                    if pct >= th and th not in triggered:
                        await cur.execute(
                            "INSERT IGNORE INTO budget_alerts (budget_id, period_start, threshold_percent) VALUES (%s, %s, %s)",
                            (b["budget_id"], cycle["start_date"], th),
                        )
                        highest_new_threshold = th

                if pct >= 80:
                    await cur.execute(
                        """
                        UPDATE budget_cycles
                        SET alert_threshold_80 = TRUE,
                            alert_threshold_90 = CASE WHEN %s >= 90 THEN TRUE ELSE alert_threshold_90 END,
                            alert_threshold_100 = CASE WHEN %s >= 100 THEN TRUE ELSE alert_threshold_100 END
                        WHERE cycle_id = %s
                        """,
                        (pct, pct, cycle["cycle_id"]),
                    )

                if highest_new_threshold is not None:
                    alerts.append({
                        "user_id": user_id,
                        "budget_id": b["budget_id"],
                        "category_id": cycle["category_id"],
                        "threshold": highest_new_threshold,
                        "current_spent": float(spent),
                        "amount_limit": float(limit),
                        "percentage": round(pct, 2),
                    })

        return alerts

    @staticmethod
    async def get_budget(budget_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM budgets WHERE budget_id = %s AND user_id = %s",
                    (budget_id, user_id),
                )
                return await cur.fetchone()

    @staticmethod
    async def _populate_cycles_spending(
        cur,
        user_id: str,
        cycles: List[Dict[str, Any]],
        children_map: Dict[str, List[str]],
    ) -> List[Dict[str, Any]]:
        if not cycles:
            return []

        min_start = min(c["start_date"] for c in cycles)
        max_end = max(c["end_date"] for c in cycles)

        await cur.execute(
            """
            SELECT DATE(transaction_date) AS tx_date, category_id, COALESCE(SUM(amount), 0) AS total_spent
            FROM transactions
            WHERE user_id = %s AND type = 'EXPENSE' AND status = 'COMPLETED'
              AND (note IS NULL OR note NOT LIKE '[Điều chỉnh số dư]%%')
              AND transaction_date >= %s AND transaction_date <= %s
            GROUP BY DATE(transaction_date), category_id
            """,
            (user_id, f"{min_start} 00:00:00", f"{max_end} 23:59:59"),
        )
        expense_rows = await cur.fetchall()

        for cycle in cycles:
            b_cat = cycle["category_id"]
            b_start = cycle["start_date"]
            b_end = cycle["end_date"]
            family_set = set(_get_all_descendants(b_cat, children_map)) if b_cat else None

            spent = Decimal(0)
            for r in expense_rows:
                tx_d = r["tx_date"]
                if b_start <= tx_d <= b_end:
                    if family_set is None or r["category_id"] in family_set:
                        spent += Decimal(str(r["total_spent"]))

            limit = Decimal(str(cycle["amount_limit"]))
            cycle["spent_amount"] = spent
            cycle["remaining_amount"] = max(Decimal(0), limit - spent)
            cycle["percentage"] = round(float((spent / limit) * 100), 2) if limit > 0 else 0.0

        return cycles

    @staticmethod
    async def list_budgets(user_id: str) -> List[Dict[str, Any]]:
        children_map, _ = await FinanceRepository.fetch_category_hierarchy()
        today = FinanceRepository._budget_today()

        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM budgets WHERE user_id = %s AND is_active = TRUE ORDER BY created_at DESC",
                    (user_id,),
                )
                templates = await cur.fetchall()
                if not templates:
                    return []

                cycles = []
                for template in templates:
                    cycle = await FinanceRepository._ensure_budget_cycle(
                        cur, template, today, for_update=False
                    )
                    cycles.append(cycle)

                return await FinanceRepository._populate_cycles_spending(
                    cur, user_id, cycles, children_map
                )

    @staticmethod
    async def list_budget_history(
        user_id: str, year: Optional[int] = None, month: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        if (year is None) != (month is None):
            raise ValueError("Both year and month are required to filter budget history")

        children_map, _ = await FinanceRepository.fetch_category_hierarchy()
        today = FinanceRepository._budget_today()

        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if year is not None and month is not None:
                    month_start, month_end = FinanceRepository.get_calendar_month_dates(
                        year, month
                    )
                    await cur.execute(
                        """
                        SELECT * FROM budget_cycles
                        WHERE user_id = %s AND end_date >= %s AND end_date <= %s
                          AND end_date < %s
                        ORDER BY end_date DESC, created_at DESC
                        LIMIT 100
                        """,
                        (user_id, month_start, month_end, today),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT * FROM budget_cycles
                        WHERE user_id = %s AND end_date < %s
                        ORDER BY end_date DESC, created_at DESC
                        LIMIT 100
                        """,
                        (user_id, today),
                    )
                cycles = list(await cur.fetchall())
                return await FinanceRepository._populate_cycles_spending(
                    cur, user_id, cycles, children_map
                )

    @staticmethod
    async def create_budget(user_id: str, payload: dict) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        budget_id = str(uuid.uuid4())
        if payload.get("start_date") and payload.get("end_date") and payload["end_date"] < payload["start_date"]:
            raise AppError("INVALID_BUDGET_DATES", "Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu", status_code=400)

        await FinanceRepository.verify_category_ownership(user_id, payload.get("category_id"), expected_type="EXPENSE")
        category_hierarchy = await FinanceRepository.fetch_category_hierarchy()
        alert_threshold = await FinanceRepository.fetch_user_alert_threshold(user_id)
        alerts: List[Dict[str, Any]] = []

        period = payload.get("period", "MONTH")
        today = FinanceRepository._budget_today()
        start_date, end_date = FinanceRepository.get_budget_period_dates(period, today)

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT budget_id FROM budgets
                        WHERE user_id = %s AND period = %s AND category_id <=> %s AND is_active = TRUE
                        FOR UPDATE
                        """,
                        (user_id, period, payload.get("category_id")),
                    )
                    if await cur.fetchone():
                        raise AppError(
                            "BUDGET_ALREADY_EXISTS",
                            "Đã có ngân sách đang hoạt động cho danh mục và chu kỳ này",
                            status_code=409,
                        )

                    await cur.execute(
                        """
                        INSERT INTO budgets (
                            budget_id, user_id, category_id, amount_limit, period,
                            start_date, end_date, is_active
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                        (
                            budget_id,
                            user_id,
                            payload.get("category_id"),
                            payload["amount_limit"],
                            period,
                            start_date,
                            end_date,
                        ),
                    )
                    budget = {
                        "budget_id": budget_id,
                        "user_id": user_id,
                        "category_id": payload.get("category_id"),
                        "amount_limit": payload["amount_limit"],
                        "period": period,
                    }
                    await FinanceRepository._ensure_budget_cycle(cur, budget, start_date, for_update=True)

                alerts = await FinanceRepository._check_and_update_budgets_atomic(
                    conn,
                    user_id=user_id,
                    category_id=payload.get("category_id"),
                    trans_date=today,
                    hierarchy=category_hierarchy,
                    alert_threshold=alert_threshold,
                )
                await conn.commit()
            except aiomysql.IntegrityError as e:
                await conn.rollback()
                if e.args and e.args[0] == 1062:
                    raise AppError(
                        "BUDGET_ALREADY_EXISTS",
                        "Đã có ngân sách đang hoạt động cho danh mục và chu kỳ này",
                        status_code=409,
                    ) from e
                raise
            except Exception as e:
                await conn.rollback()
                raise e

        budgets = await FinanceRepository.list_budgets(user_id)
        created = next((b for b in budgets if b["budget_id"] == budget_id), None)
        if not created:
            raise RuntimeError("Created budget was not returned by the budget listing")
        return created, alerts

    @staticmethod
    async def update_budget(budget_id: str, user_id: str, payload: dict) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        if payload.get("start_date") and payload.get("end_date") and payload["end_date"] < payload["start_date"]:
            raise AppError("INVALID_BUDGET_DATES", "Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu", status_code=400)
        if "category_id" in payload and payload["category_id"]:
            await FinanceRepository.verify_category_ownership(user_id, payload["category_id"], expected_type="EXPENSE")

        category_hierarchy = await FinanceRepository.fetch_category_hierarchy()
        alert_threshold = await FinanceRepository.fetch_user_alert_threshold(user_id)
        alerts: List[Dict[str, Any]] = []
        today = FinanceRepository._budget_today()

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT * FROM budgets
                        WHERE budget_id = %s AND user_id = %s AND is_active = TRUE
                        FOR UPDATE
                        """,
                        (budget_id, user_id),
                    )
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        raise AppError("BUDGET_NOT_FOUND", "Không tìm thấy ngân sách cần cập nhật", status_code=404)

                    category_id = payload.get("category_id") if "category_id" in payload else existing["category_id"]
                    period = payload.get("period") or existing["period"]
                    amount_limit = payload.get("amount_limit")
                    if amount_limit is None:
                        amount_limit = existing["amount_limit"]

                    if category_id != existing["category_id"] or period != existing["period"]:
                        await cur.execute(
                            """
                            SELECT budget_id FROM budgets
                            WHERE user_id = %s AND period = %s AND category_id <=> %s
                              AND is_active = TRUE AND budget_id != %s
                            FOR UPDATE
                            """,
                            (user_id, period, category_id, budget_id),
                        )
                        if await cur.fetchone():
                            raise AppError(
                                "BUDGET_ALREADY_EXISTS",
                                "Đã có ngân sách đang hoạt động cho danh mục và chu kỳ này",
                                status_code=409,
                            )

                    new_start, new_end = FinanceRepository.get_budget_period_dates(period, today)
                    updates = ["start_date = %s", "end_date = %s"]
                    params: List[Any] = [new_start, new_end]
                    if "category_id" in payload:
                        updates.append("category_id = %s")
                        params.append(category_id)
                    if payload.get("amount_limit") is not None:
                        updates.append("amount_limit = %s")
                        params.append(amount_limit)
                    if payload.get("period") is not None:
                        updates.append("period = %s")
                        params.append(period)

                    params.extend([budget_id, user_id])
                    await cur.execute(
                        f"UPDATE budgets SET {', '.join(updates)} WHERE budget_id = %s AND user_id = %s",
                        tuple(params),
                    )

                    if period != existing["period"]:
                        old_start, _ = FinanceRepository.get_budget_period_dates(existing["period"], today)
                        await cur.execute(
                            "DELETE FROM budget_cycles WHERE budget_id = %s AND period = %s AND end_date >= %s",
                            (budget_id, existing["period"], today),
                        )
                        await cur.execute(
                            "DELETE FROM budget_alerts WHERE budget_id = %s AND period_start = %s",
                            (budget_id, old_start),
                        )

                    await cur.execute(
                        "SELECT * FROM budgets WHERE budget_id = %s AND user_id = %s",
                        (budget_id, user_id),
                    )
                    updated = await cur.fetchone()
                    cycle = await FinanceRepository._ensure_budget_cycle(
                        cur, updated, today, for_update=True
                    )

                    if category_id != existing["category_id"] or period != existing["period"]:
                        await cur.execute(
                            "DELETE FROM budget_alerts WHERE budget_id = %s AND period_start = %s",
                            (budget_id, cycle["start_date"]),
                        )

                    if (
                        category_id != existing["category_id"]
                        or amount_limit != existing["amount_limit"]
                        or period != existing["period"]
                    ):
                        await cur.execute(
                            """
                            UPDATE budget_cycles
                            SET category_id = %s,
                                amount_limit = %s,
                                alert_threshold_80 = FALSE,
                                alert_threshold_90 = FALSE,
                                alert_threshold_100 = FALSE
                            WHERE cycle_id = %s
                            """,
                            (category_id, amount_limit, cycle["cycle_id"]),
                        )
                        cycle["category_id"] = category_id
                        cycle["amount_limit"] = amount_limit

                    await FinanceRepository._reconcile_single_cycle_alerts_atomic(
                        cur, cycle, category_hierarchy[0]
                    )

                alerts = await FinanceRepository._check_and_update_budgets_atomic(
                    conn,
                    user_id=user_id,
                    category_id=category_id,
                    trans_date=today,
                    hierarchy=category_hierarchy,
                    alert_threshold=alert_threshold,
                )
                await conn.commit()
            except aiomysql.IntegrityError as e:
                await conn.rollback()
                if e.args and e.args[0] == 1062:
                    raise AppError(
                        "BUDGET_ALREADY_EXISTS",
                        "Đã có ngân sách đang hoạt động cho danh mục và chu kỳ này",
                        status_code=409,
                    ) from e
                raise
            except Exception:
                await conn.rollback()
                raise

        budgets = await FinanceRepository.list_budgets(user_id)
        updated_budget = next((b for b in budgets if b["budget_id"] == budget_id), None)
        if not updated_budget:
            raise RuntimeError("Updated budget was not returned by the budget listing")
        return updated_budget, alerts

    @staticmethod
    async def delete_budget(budget_id: str, user_id: str):
        today = FinanceRepository._budget_today()
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT period FROM budgets WHERE budget_id = %s AND user_id = %s AND is_active = TRUE FOR UPDATE",
                        (budget_id, user_id),
                    )
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        raise AppError("BUDGET_NOT_FOUND", "Không tìm thấy ngân sách cần xóa", status_code=404)

                    cur_start, _ = FinanceRepository.get_budget_period_dates(existing["period"], today)
                    await cur.execute(
                        "UPDATE budgets SET is_active = FALSE WHERE budget_id = %s AND user_id = %s",
                        (budget_id, user_id),
                    )
                    # Remove unfinished current cycle so recreating a budget in the same period leaves no duplicate ghost snapshot,
                    # while keeping all completed historical cycles (end_date < today) intact.
                    await cur.execute(
                        "DELETE FROM budget_cycles WHERE budget_id = %s AND end_date >= %s",
                        (budget_id, today),
                    )
                    await cur.execute(
                        "DELETE FROM budget_alerts WHERE budget_id = %s AND period_start = %s",
                        (budget_id, cur_start),
                    )
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise

    # --- RECURRING RULES ---
    @staticmethod
    async def create_recurring_rule(user_id: str, payload: dict) -> Dict[str, Any]:
        recurring_id = str(uuid.uuid4())
        await FinanceRepository.verify_category_ownership(user_id, payload["category_id"], expected_type=payload["type"])
        next_run: datetime.date = payload["next_run_date"]
        anchor_day = next_run.day if payload["frequency"] == "MONTHLY" else None

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    if payload.get("wallet_id"):
                        await cur.execute(
                            "SELECT wallet_id FROM wallets WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE'",
                            (payload["wallet_id"], user_id),
                        )
                        if not await cur.fetchone():
                            raise AppError("WALLET_NOT_FOUND", "Ví chỉ định cho quy tắc định kỳ không tồn tại hoặc đã lưu trữ", status_code=404)

                    await cur.execute(
                        """
                        INSERT INTO recurring_rules (
                            recurring_id, user_id, wallet_id, category_id, amount, type, note, frequency, anchor_day, next_run_date
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            recurring_id,
                            user_id,
                            payload.get("wallet_id"),
                            payload["category_id"],
                            payload["amount"],
                            payload["type"],
                            payload.get("note", ""),
                            payload["frequency"],
                            anchor_day,
                            next_run,
                        ),
                    )
                    await cur.execute("SELECT * FROM recurring_rules WHERE recurring_id = %s", (recurring_id,))
                    created = await cur.fetchone()
                await conn.commit()
                return created
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def list_recurring_rules(user_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM recurring_rules WHERE user_id = %s ORDER BY created_at DESC",
                    (user_id,),
                )
                return await cur.fetchall()

    @staticmethod
    async def update_recurring_rule(recurring_id: str, user_id: str, payload: dict) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM recurring_rules WHERE recurring_id = %s AND user_id = %s",
                    (recurring_id, user_id),
                )
                existing = await cur.fetchone()
        if not existing:
            return None

        effective_type = payload.get("type") if payload.get("type") is not None else existing["type"]
        effective_cat = payload.get("category_id") if payload.get("category_id") is not None else existing["category_id"]
        effective_freq = payload.get("frequency") if payload.get("frequency") is not None else existing["frequency"]
        effective_next_run = payload.get("next_run_date") if payload.get("next_run_date") is not None else existing["next_run_date"]

        if ("category_id" in payload and payload["category_id"]) or ("type" in payload and payload["type"]):
            await FinanceRepository.verify_category_ownership(user_id, effective_cat, expected_type=effective_type)

        allowed = ["wallet_id", "category_id", "amount", "type", "frequency", "next_run_date", "note", "is_active"]
        updates = []
        params: List[Any] = []
        for field in allowed:
            if field in payload and (payload[field] is not None or field == "wallet_id"):
                updates.append(f"{field} = %s")
                params.append(payload[field])

        if "next_run_date" in payload or "frequency" in payload:
            if effective_freq == "MONTHLY" and isinstance(effective_next_run, datetime.date):
                updates.append("anchor_day = %s")
                params.append(effective_next_run.day)
            elif effective_freq != "MONTHLY":
                updates.append("anchor_day = %s")
                params.append(None)

        if not updates:
            return existing

        params.extend([recurring_id, user_id])
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    if payload.get("wallet_id"):
                        await cur.execute(
                            "SELECT wallet_id FROM wallets WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE'",
                            (payload["wallet_id"], user_id),
                        )
                        if not await cur.fetchone():
                            raise AppError("WALLET_NOT_FOUND", "Ví chỉ định không tồn tại hoặc đã lưu trữ", status_code=404)
                    await cur.execute(
                        "SELECT recurring_id FROM recurring_rules WHERE recurring_id = %s AND user_id = %s FOR UPDATE",
                        (recurring_id, user_id),
                    )
                    if not await cur.fetchone():
                        await conn.rollback()
                        return None
                    await cur.execute(
                        f"UPDATE recurring_rules SET {', '.join(updates)} WHERE recurring_id = %s AND user_id = %s",
                        tuple(params),
                    )
                    await cur.execute(
                        "SELECT * FROM recurring_rules WHERE recurring_id = %s AND user_id = %s",
                        (recurring_id, user_id),
                    )
                    updated_row = await cur.fetchone()
                await conn.commit()
                return updated_row
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def delete_recurring_rule(recurring_id: str, user_id: str) -> bool:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "DELETE FROM recurring_rules WHERE recurring_id = %s AND user_id = %s",
                        (recurring_id, user_id),
                    )
                    deleted = cur.rowcount > 0
                await conn.commit()
                return deleted
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def list_due_recurring_rules(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        today = _vn_today()
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if user_id:
                    await cur.execute(
                        "SELECT * FROM recurring_rules WHERE is_active = TRUE AND next_run_date <= %s AND user_id = %s",
                        (today, user_id),
                    )
                else:
                    await cur.execute(
                        "SELECT * FROM recurring_rules WHERE is_active = TRUE AND next_run_date <= %s",
                        (today,),
                    )
                return await cur.fetchall()

    @staticmethod
    def _compute_next_recurring_date(
        cur_next: datetime.date, freq: str, anchor_day: Optional[int] = None
    ) -> datetime.date:
        if freq == "DAILY":
            return cur_next + datetime.timedelta(days=1)
        if freq == "WEEKLY":
            return cur_next + datetime.timedelta(weeks=1)
        if freq == "MONTHLY":
            month = cur_next.month % 12 + 1
            year = cur_next.year + (cur_next.month // 12)
            max_days = calendar.monthrange(year, month)[1]
            desired_day = anchor_day if anchor_day else cur_next.day
            day = min(desired_day, max_days)
            return datetime.date(year, month, day)
        return cur_next + datetime.timedelta(days=1)

    @staticmethod
    async def execute_single_recurring_rule_atomic(
        recurring_id: str,
        category_hierarchy: Tuple[Dict[str, List[str]], Dict[str, str]],
        alert_threshold: int,
    ) -> Tuple[int, List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        Atomically claim a due recurring rule using MySQL 8.0 FOR UPDATE SKIP LOCKED,
        resolve an active wallet (falling back to default active wallet if target wallet was archived),
        generate missed cycles (up to 12 catch-up periods max) with balance sufficiency guard for expenses,
        adjust wallet balance, recalculate budget alerts, and advance next_run_date past today inside ONE ACID transaction.
        """
        alerts_to_trigger: List[Dict[str, Any]] = []
        today = _vn_today()
        now_dt = _vn_now()
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT * FROM recurring_rules
                        WHERE recurring_id = %s AND is_active = TRUE AND next_run_date <= %s
                        FOR UPDATE SKIP LOCKED
                        """,
                        (recurring_id, today),
                    )
                    rule = await cur.fetchone()
                    if not rule:
                        await conn.rollback()
                        return 0, [], None

                    r_user_id = rule["user_id"]
                    wallet_id = rule.get("wallet_id")
                    target_wallet = None

                    if wallet_id:
                        locked = await FinanceRepository._lock_wallets_ordered(
                            cur, r_user_id, [wallet_id], active_only=True
                        )
                        target_wallet = locked.get(wallet_id)

                    if not target_wallet:
                        await cur.execute(
                            """
                            SELECT * FROM wallets
                            WHERE user_id = %s AND status = 'ACTIVE'
                            ORDER BY is_default DESC, created_at ASC
                            LIMIT 1 FOR UPDATE
                            """,
                            (r_user_id,),
                        )
                        target_wallet = await cur.fetchone()
                        wallet_id = target_wallet["wallet_id"] if target_wallet else None

                    if not wallet_id or not target_wallet:
                        await conn.rollback()
                        return 0, [], None

                    amount = Decimal(str(rule["amount"]))
                    trans_type = rule["type"]
                    category_id = rule["category_id"]
                    note = f"[Tự động] {rule.get('note') or ''}".strip()
                    freq = rule["frequency"]
                    anchor_day = rule.get("anchor_day") or rule["next_run_date"].day
                    cur_balance = Decimal(str(target_wallet["balance"]))

                    # Build catch-up schedule (capped at 12 periods to prevent runaway flood)
                    due_dates: List[datetime.date] = []
                    cursor_date: datetime.date = rule["next_run_date"]
                    while cursor_date <= today and len(due_dates) < 12:
                        due_dates.append(cursor_date)
                        cursor_date = FinanceRepository._compute_next_recurring_date(cursor_date, freq, anchor_day)
                    while cursor_date <= today:
                        cursor_date = FinanceRepository._compute_next_recurring_date(cursor_date, freq, anchor_day)

                    generated = 0
                    insufficient_stopped = False
                    first_unexecuted_date: Optional[datetime.date] = None
                    last_trans_date = now_dt
                    for run_d in due_dates:
                        if trans_type == "EXPENSE" and cur_balance < amount:
                            insufficient_stopped = True
                            first_unexecuted_date = run_d
                            break
                        tx_dt = now_dt if run_d == today else datetime.datetime.combine(run_d, now_dt.time())
                        last_trans_date = tx_dt
                        await cur.execute(
                            """
                            INSERT INTO transactions (
                                transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                                attachment_id, amount, type, transaction_date, note, recurring_id
                            ) VALUES (%s, %s, %s, %s, NULL, NULL, %s, %s, %s, %s, %s)
                            """,
                            (
                                str(uuid.uuid4()),
                                r_user_id,
                                category_id,
                                wallet_id,
                                amount,
                                trans_type,
                                tx_dt,
                                note,
                                recurring_id,
                            ),
                        )
                        if trans_type == "INCOME":
                            cur_balance += amount
                        elif trans_type == "EXPENSE":
                            cur_balance -= amount
                        generated += 1

                    if generated == 0:
                        await conn.rollback()
                        insuff_meta = None
                        if insufficient_stopped:
                            dedup_key = (recurring_id, str(today))
                            if dedup_key not in _insufficient_recurring_notified:
                                _insufficient_recurring_notified[dedup_key] = time.monotonic()
                                while len(_insufficient_recurring_notified) > _CACHE_MAX_USERS:
                                    _insufficient_recurring_notified.popitem(last=False)
                                insuff_meta = {
                                    "insufficient_balance": True,
                                    "user_id": r_user_id,
                                    "amount": float(amount),
                                    "type": trans_type,
                                    "note": rule.get("note") or "",
                                    "category_id": category_id,
                                    "wallet_name": target_wallet.get("name") or "Ví mặc định",
                                    "generated_count": 0,
                                }
                        return 0, [], insuff_meta

                    await cur.execute(
                        "UPDATE wallets SET balance = %s WHERE wallet_id = %s AND user_id = %s",
                        (cur_balance, wallet_id, r_user_id),
                    )

                    if trans_type == "EXPENSE":
                        alerts_to_trigger = await FinanceRepository._check_and_update_budgets_atomic(
                            conn,
                            r_user_id,
                            category_id,
                            last_trans_date,
                            hierarchy=category_hierarchy,
                            alert_threshold=alert_threshold,
                        )

                    effective_next_cursor = first_unexecuted_date if (insufficient_stopped and first_unexecuted_date) else cursor_date
                    await cur.execute(
                        "UPDATE recurring_rules SET next_run_date = %s, anchor_day = COALESCE(anchor_day, %s) WHERE recurring_id = %s",
                        (effective_next_cursor, anchor_day if freq == "MONTHLY" else None, recurring_id),
                    )

                await conn.commit()
                meta = {
                    "user_id": r_user_id,
                    "amount": float(amount * generated),
                    "unit_amount": float(amount),
                    "type": trans_type,
                    "note": rule.get("note") or "",
                    "category_id": category_id,
                    "wallet_name": target_wallet.get("name") or "Ví mặc định",
                    "generated_count": generated,
                    "insufficient_partial": insufficient_stopped,
                }
                return generated, alerts_to_trigger, meta
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def update_recurring_next_run(recurring_id: str, next_date: datetime.date):
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE recurring_rules SET next_run_date = %s WHERE recurring_id = %s",
                        (next_date, recurring_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

    # --- WALLETS & ACCOUNTS ---
    @staticmethod
    async def list_wallets(user_id: str, include_archived: bool = False) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if include_archived:
                    await cur.execute(
                        "SELECT * FROM wallets WHERE user_id = %s ORDER BY status ASC, is_default DESC, created_at ASC",
                        (user_id,),
                    )
                else:
                    await cur.execute(
                        "SELECT * FROM wallets WHERE user_id = %s AND status = 'ACTIVE' ORDER BY is_default DESC, created_at ASC",
                        (user_id,),
                    )
                return await cur.fetchall()

    @staticmethod
    async def get_wallet(wallet_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM wallets WHERE wallet_id = %s AND user_id = %s",
                    (wallet_id, user_id),
                )
                return await cur.fetchone()

    @staticmethod
    async def create_wallet(user_id: str, payload: dict) -> Dict[str, Any]:
        wallet_id = str(uuid.uuid4())
        name = payload["name"]
        wallet_type = payload.get("wallet_type", "CASH")
        initial_balance = Decimal(str(payload.get("initial_balance", 0)))
        currency = payload.get("currency", "VND")
        icon = payload.get("icon", "Wallet")
        color = payload.get("color", "#10B981")
        account_number = payload.get("account_number") or None
        is_default = payload.get("is_default", False)

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    if is_default:
                        await cur.execute("UPDATE wallets SET is_default = FALSE WHERE user_id = %s", (user_id,))
                    await cur.execute(
                        """
                        INSERT INTO wallets (
                            wallet_id, user_id, name, wallet_type, balance, 
                            initial_balance, currency, icon, color, account_number, is_default, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'ACTIVE')
                        """,
                        (
                            wallet_id,
                            user_id,
                            name,
                            wallet_type,
                            initial_balance,
                            initial_balance,
                            currency,
                            icon,
                            color,
                            account_number,
                            is_default,
                        ),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await FinanceRepository.get_wallet(wallet_id, user_id)

    @staticmethod
    async def update_wallet(wallet_id: str, user_id: str, payload: dict) -> Optional[Dict[str, Any]]:
        updates = []
        params = []
        if "name" in payload and payload["name"] is not None:
            updates.append("name = %s")
            params.append(payload["name"])
        if "wallet_type" in payload and payload["wallet_type"] is not None:
            updates.append("wallet_type = %s")
            params.append(payload["wallet_type"])
        if "icon" in payload and payload["icon"] is not None:
            updates.append("icon = %s")
            params.append(payload["icon"])
        if "color" in payload and payload["color"] is not None:
            updates.append("color = %s")
            params.append(payload["color"])
        if "account_number" in payload:
            # Cho phép gửi null để xoá số tài khoản đã lưu
            updates.append("account_number = %s")
            params.append(payload["account_number"] or None)
        if "is_default" in payload and payload["is_default"] is not None:
            updates.append("is_default = %s")
            params.append(payload["is_default"])

        if updates:
            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor() as cur:
                        if payload.get("is_default"):
                            await cur.execute("UPDATE wallets SET is_default = FALSE WHERE user_id = %s", (user_id,))
                        params.extend([wallet_id, user_id])
                        sql = f"UPDATE wallets SET {', '.join(updates)} WHERE wallet_id = %s AND user_id = %s"
                        await cur.execute(sql, tuple(params))
                    await conn.commit()
                except Exception as e:
                    await conn.rollback()
                    raise e
        return await FinanceRepository.get_wallet(wallet_id, user_id)

    @staticmethod
    async def archive_wallet(wallet_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT wallet_id, is_default, linked_app_id, linked_connection_id
                        FROM wallets
                        WHERE wallet_id = %s AND user_id = %s
                        FOR UPDATE
                        """,
                        (wallet_id, user_id),
                    )
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        return None
                    was_default = bool(existing.get("is_default"))
                    await cur.execute(
                        """
                        UPDATE wallets
                        SET status = 'ARCHIVED',
                            is_default = FALSE,
                            linked_app_id = NULL,
                            linked_connection_id = NULL
                        WHERE wallet_id = %s AND user_id = %s
                        """,
                        (wallet_id, user_id),
                    )
                    if was_default:
                        await cur.execute(
                            "SELECT wallet_id FROM wallets WHERE user_id = %s AND status = 'ACTIVE' ORDER BY created_at ASC LIMIT 1 FOR UPDATE",
                            (user_id,),
                        )
                        next_def = await cur.fetchone()
                        if next_def:
                            await cur.execute(
                                "UPDATE wallets SET is_default = TRUE WHERE wallet_id = %s AND user_id = %s",
                                (next_def["wallet_id"], user_id),
                            )
                await conn.commit()
                return existing
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def link_integration_wallet_atomic(payload: dict) -> Dict[str, Any]:
        user_id = payload["user_id"]
        connection_id = payload["connection_id"]
        app_id = payload["app_id"]
        target_wallet_id = payload.get("target_wallet_id")
        account_number = (payload.get("account_number") or "")[:32] or None

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    if target_wallet_id:
                        await cur.execute(
                            """
                            SELECT * FROM wallets
                            WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE'
                            FOR UPDATE
                            """,
                            (target_wallet_id, user_id),
                        )
                        existing = await cur.fetchone()
                        if not existing:
                            raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví đích cần gắn liên kết", status_code=404)
                        if existing.get("linked_connection_id"):
                            raise AppError(
                                "WALLET_ALREADY_LINKED",
                                "Ví này đang được liên kết với một kết nối ứng dụng khác",
                                status_code=409,
                            )
                        await cur.execute(
                            """
                            UPDATE wallets
                            SET linked_app_id = %s,
                                linked_connection_id = %s,
                                icon = COALESCE(%s, icon),
                                account_number = COALESCE(%s, account_number)
                            WHERE wallet_id = %s AND user_id = %s
                            """,
                            (app_id, connection_id, payload.get("icon"), account_number, target_wallet_id, user_id),
                        )
                        wallet_id = target_wallet_id
                    else:
                        wallet_id = str(uuid.uuid4())
                        init_bal = Decimal(str(payload.get("initial_balance", 0)))
                        await cur.execute(
                            "SELECT COUNT(*) AS cnt FROM wallets WHERE user_id = %s AND status = 'ACTIVE'",
                            (user_id,),
                        )
                        cnt_row = await cur.fetchone()
                        make_default = int((cnt_row or {}).get("cnt") or 0) == 0
                        await cur.execute(
                            """
                            INSERT INTO wallets (
                                wallet_id, user_id, name, wallet_type, balance,
                                initial_balance, currency, icon, color, account_number,
                                linked_app_id, linked_connection_id, is_default, status
                            ) VALUES (%s, %s, %s, %s, %s, %s, 'VND', %s, %s, %s, %s, %s, %s, 'ACTIVE')
                            """,
                            (
                                wallet_id,
                                user_id,
                                payload["name"],
                                payload.get("wallet_type", "BANK"),
                                init_bal,
                                init_bal,
                                payload.get("icon", "Building2"),
                                payload.get("color", "#2563EB"),
                                account_number,
                                app_id,
                                connection_id,
                                make_default,
                            ),
                        )
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        created = await FinanceRepository.get_wallet(wallet_id, user_id)
        assert created is not None
        return created

    @staticmethod
    async def restore_wallet(wallet_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT wallet_id FROM wallets WHERE wallet_id = %s AND user_id = %s FOR UPDATE",
                        (wallet_id, user_id),
                    )
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        return None
                    await cur.execute(
                        "UPDATE wallets SET status = 'ACTIVE' WHERE wallet_id = %s AND user_id = %s",
                        (wallet_id, user_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await FinanceRepository.get_wallet(wallet_id, user_id)

    @staticmethod
    async def adjust_wallet_balance_atomic(
        wallet_id: str, user_id: str, actual_balance: Decimal, note: str = ""
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT * FROM wallets WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE' FOR UPDATE",
                        (wallet_id, user_id),
                    )
                    wallet = await cur.fetchone()
                    if not wallet:
                        await conn.rollback()
                        return None, None

                    current_balance = Decimal(str(wallet["balance"]))
                    diff = actual_balance - current_balance
                    if diff == 0:
                        await conn.commit()
                        return wallet, None

                    trans_id = str(uuid.uuid4())
                    trans_type = "INCOME" if diff > 0 else "EXPENSE"
                    abs_amount = abs(diff)
                    clean_note = (note or "").strip()
                    adj_note = (
                        f"[Điều chỉnh số dư] {clean_note}"
                        if clean_note
                        else f"[Điều chỉnh số dư] Đối soát ví {wallet['name']}"
                    )

                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            amount, type, transaction_date, note, status
                        ) VALUES (%s, %s, NULL, %s, NULL, %s, %s, %s, %s, 'COMPLETED')
                        """,
                        (
                            trans_id,
                            user_id,
                            wallet_id,
                            abs_amount,
                            trans_type,
                            _vn_now(),
                            adj_note,
                        ),
                    )
                    await cur.execute(
                        "UPDATE wallets SET balance = %s WHERE wallet_id = %s AND user_id = %s",
                        (actual_balance, wallet_id, user_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

        updated_wallet = await FinanceRepository.get_wallet(wallet_id, user_id)
        adj_tx = await FinanceRepository.get_transaction(trans_id, user_id)
        return updated_wallet, adj_tx

    @staticmethod
    async def find_matching_expense_transaction(
        user_id: str,
        amount: Decimal,
        reference_date: Optional[datetime.datetime] = None,
        window_days: int = 3,
        hints: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Finds an existing EXPENSE transaction matching exact amount within ±window_days to prevent double-counting
        when a utility bill is paid through an already-linked bank/e-wallet or logged manually."""
        ref = reference_date or _vn_now()
        low = ref - datetime.timedelta(days=window_days)
        high = ref + datetime.timedelta(days=window_days)
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT t.transaction_id, t.wallet_id, t.amount, t.transaction_date, t.note,
                           w.name AS wallet_name
                    FROM transactions t
                    LEFT JOIN wallets w ON w.wallet_id = t.wallet_id
                    WHERE t.user_id = %s
                      AND t.type = 'EXPENSE'
                      AND t.status = 'COMPLETED'
                      AND t.amount = %s
                      AND t.transaction_date BETWEEN %s AND %s
                      AND NOT (t.category_id IS NULL AND t.note LIKE '[Điều chỉnh số dư]%%')
                    ORDER BY ABS(TIMESTAMPDIFF(SECOND, t.transaction_date, %s)) ASC
                    LIMIT 10
                    """,
                    (user_id, amount, low, high, ref),
                )
                candidates = await cur.fetchall()
        if not candidates:
            return None

        clean_hints = [h.strip().lower() for h in (hints or []) if h and len(h.strip()) >= 2]
        best = None
        best_score = -1
        for c in candidates:
            note_l = str(c.get("note") or "").lower()
            score = sum(2 if h in note_l else 0 for h in clean_hints)
            # Prefer non-manual/bank synced transactions slightly when scores tie
            if "[đồng bộ" in note_l:
                score += 1
            if score > best_score:
                best_score = score
                best = c
        return best

    @staticmethod
    async def create_transfer_atomic(
        user_id: str,
        from_wallet_id: str,
        to_wallet_id: str,
        amount: Decimal,
        note: str,
        trans_date: datetime.datetime,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        if from_wallet_id == to_wallet_id:
            raise AppError("INVALID_TRANSFER", "Ví nguồn và ví đích không được trùng nhau", status_code=400)

        if idempotency_key:
            existing_idem = await FinanceRepository.get_transaction_by_idempotency_key(user_id, idempotency_key)
            if existing_idem:
                FinanceRepository._assert_idempotent_payload_matches(
                    existing_idem,
                    expected_type="TRANSFER",
                    expected_amount=amount,
                    expected_wallet_id=from_wallet_id,
                    expected_to_wallet_id=to_wallet_id,
                    expected_category_id=None,
                )
                return existing_idem

        transaction_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # Lock both wallets in strictly ascending wallet_id order to prevent AB-BA deadlocks
                    locked = await FinanceRepository._lock_wallets_ordered(
                        cur, user_id, [from_wallet_id, to_wallet_id], active_only=True
                    )
                    from_w = locked.get(from_wallet_id)
                    if not from_w:
                        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví nguồn đang hoạt động", status_code=404)

                    to_w = locked.get(to_wallet_id)
                    if not to_w:
                        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví đích đang hoạt động", status_code=404)

                    if Decimal(str(from_w["balance"])) < amount:
                        raise AppError(
                            "INSUFFICIENT_BALANCE",
                            f"Số dư ví nguồn '{from_w['name']}' không đủ để thực hiện chuyển tiền",
                            status_code=400,
                        )

                    # Insert transfer transaction record first so duplicate Idempotency-Key fails before balance updates
                    transfer_note = note or f"Chuyển tiền: {from_w['name']} -> {to_w['name']}"
                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            amount, type, transaction_date, note, idempotency_key, status
                        ) VALUES (%s, %s, NULL, %s, %s, %s, 'TRANSFER', %s, %s, %s, 'COMPLETED')
                        """,
                        (
                            transaction_id,
                            user_id,
                            from_wallet_id,
                            to_wallet_id,
                            amount,
                            trans_date,
                            transfer_note,
                            idempotency_key,
                        ),
                    )

                    # Deduct from from_wallet, add to to_wallet
                    await cur.execute(
                        "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                        (amount, from_wallet_id, user_id),
                    )
                    await cur.execute(
                        "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                        (amount, to_wallet_id, user_id),
                    )
                await conn.commit()
            except aiomysql.IntegrityError as ie:
                await conn.rollback()
                if idempotency_key and ie.args and ie.args[0] == 1062:
                    existing_idem = await FinanceRepository.get_transaction_by_idempotency_key(user_id, idempotency_key)
                    if existing_idem:
                        FinanceRepository._assert_idempotent_payload_matches(
                            existing_idem,
                            expected_type="TRANSFER",
                            expected_amount=amount,
                            expected_wallet_id=from_wallet_id,
                            expected_to_wallet_id=to_wallet_id,
                            expected_category_id=None,
                        )
                        return existing_idem
                raise ie
            except Exception as e:
                await conn.rollback()
                raise e
        return await FinanceRepository.get_transaction(transaction_id, user_id)

    @staticmethod
    async def get_platform_adoption_stats() -> Dict[str, Any]:
        """Return anonymized feature-adoption counts without exposing private user balances or amounts."""
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT COUNT(*) AS active_wallets FROM wallets WHERE status = 'ACTIVE'")
                w_row = await cur.fetchone() or {}

                await cur.execute(
                    """
                    SELECT
                        COUNT(*) AS total_transactions,
                        COALESCE(SUM(CASE WHEN created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY) THEN 1 ELSE 0 END), 0) AS transactions_30d
                    FROM transactions
                    WHERE status = 'COMPLETED'
                    """
                )
                t_row = await cur.fetchone() or {}

                await cur.execute("SELECT COUNT(*) AS active_budgets FROM budgets WHERE is_active = TRUE")
                b_row = await cur.fetchone() or {}

                await cur.execute("SELECT COUNT(*) AS active_recurring_rules FROM recurring_rules WHERE is_active = TRUE")
                r_row = await cur.fetchone() or {}

                return {
                    "active_wallets": int(w_row.get("active_wallets", 0)),
                    "total_transactions": int(t_row.get("total_transactions", 0)),
                    "transactions_30d": int(t_row.get("transactions_30d", 0)),
                    "active_budgets": int(b_row.get("active_budgets", 0)),
                    "active_recurring_rules": int(r_row.get("active_recurring_rules", 0)),
                }

    @staticmethod
    async def purge_user_data(user_id: str) -> Dict[str, int]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute("DELETE FROM transactions WHERE user_id = %s", (user_id,))
                    tx_deleted = cur.rowcount
                    await cur.execute("DELETE FROM budget_cycles WHERE user_id = %s", (user_id,))
                    await cur.execute("DELETE FROM budgets WHERE user_id = %s", (user_id,))
                    b_deleted = cur.rowcount
                    await cur.execute("DELETE FROM recurring_rules WHERE user_id = %s", (user_id,))
                    r_deleted = cur.rowcount
                    await cur.execute("DELETE FROM wallets WHERE user_id = %s", (user_id,))
                    w_deleted = cur.rowcount
                await conn.commit()
                return {
                    "transactions": tx_deleted,
                    "budgets": b_deleted,
                    "recurring_rules": r_deleted,
                    "wallets": w_deleted,
                }
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def init_default_wallet_if_empty(user_id: str) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT * FROM wallets WHERE user_id = %s ORDER BY is_default DESC, created_at ASC LIMIT 1 FOR UPDATE",
                        (user_id,),
                    )
                    existing = await cur.fetchone()
                    if existing:
                        await conn.commit()
                        return existing

                    wallet_id = str(uuid.uuid4())
                    await cur.execute(
                        """
                        INSERT INTO wallets (
                            wallet_id, user_id, name, wallet_type, balance,
                            initial_balance, currency, icon, color, account_number, is_default, status
                        ) VALUES (%s, %s, 'Ví tiền mặt', 'CASH', 0, 0, 'VND', 'Wallet', '#247A61', NULL, TRUE, 'ACTIVE')
                        """,
                        (wallet_id, user_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await FinanceRepository.get_wallet(wallet_id, user_id)

    @staticmethod
    async def get_category_usage_map() -> Dict[str, int]:
        usage: Dict[str, int] = {}
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                for sql in (
                    "SELECT category_id, COUNT(*) AS cnt FROM transactions WHERE category_id IS NOT NULL AND status = 'COMPLETED' GROUP BY category_id",
                    "SELECT category_id, COUNT(*) AS cnt FROM budgets WHERE category_id IS NOT NULL AND is_active = TRUE GROUP BY category_id",
                    "SELECT category_id, COUNT(*) AS cnt FROM recurring_rules WHERE category_id IS NOT NULL GROUP BY category_id",
                ):
                    await cur.execute(sql)
                    for r in await cur.fetchall():
                        cid = r["category_id"]
                        usage[cid] = usage.get(cid, 0) + int(r["cnt"])
        return usage

    @staticmethod
    async def list_users_with_transactions_today() -> List[str]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT DISTINCT user_id
                    FROM transactions
                    WHERE status = 'COMPLETED'
                      AND (DATE(transaction_date) = CURDATE() OR DATE(created_at) = CURDATE())
                    """
                )
                rows = await cur.fetchall()
                return [r["user_id"] for r in rows]

    @staticmethod
    async def aggregate_user_analytics(
        user_id: str,
        from_date: Optional[datetime.datetime] = None,
        to_date: Optional[datetime.datetime] = None,
    ) -> Dict[str, Any]:
        """In-DB SQL aggregation for unlimited transaction history (eliminates 100k HTTP pagination cap)."""
        base_clauses = ["user_id = %s", "status = 'COMPLETED'"]
        base_params: List[Any] = [user_id]
        if from_date:
            base_clauses.append("transaction_date >= %s")
            base_params.append(from_date)
        if to_date:
            base_clauses.append("transaction_date <= %s")
            base_params.append(to_date)

        # Exclude wallet balance reconciliation adjustments from real income/expense cashflow
        cashflow_clauses = base_clauses + ["NOT (category_id IS NULL AND note LIKE '[Điều chỉnh số dư]%%')"]
        where_cf = " AND ".join(cashflow_clauses)

        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    f"""
                    SELECT
                        COALESCE(SUM(CASE WHEN type = 'INCOME' THEN amount ELSE 0 END), 0) AS total_income,
                        COALESCE(SUM(CASE WHEN type = 'EXPENSE' THEN amount ELSE 0 END), 0) AS total_expense,
                        COALESCE(SUM(CASE WHEN type = 'EXPENSE' THEN 1 ELSE 0 END), 0) AS expense_count,
                        COUNT(*) AS transaction_count
                    FROM transactions
                    WHERE {where_cf}
                    """,
                    tuple(base_params),
                )
                summary_row = await cur.fetchone() or {}

                await cur.execute(
                    f"""
                    SELECT category_id, COALESCE(SUM(amount), 0) AS total_amount
                    FROM transactions
                    WHERE {where_cf} AND type = 'EXPENSE'
                    GROUP BY category_id
                    ORDER BY total_amount DESC
                    """,
                    tuple(base_params),
                )
                cat_rows = await cur.fetchall()

                await cur.execute(
                    f"""
                    SELECT
                        DATE_FORMAT(transaction_date, '%%Y-%%m-%%d') AS tx_date,
                        COALESCE(SUM(CASE WHEN type = 'INCOME' THEN amount ELSE 0 END), 0) AS income,
                        COALESCE(SUM(CASE WHEN type = 'EXPENSE' THEN amount ELSE 0 END), 0) AS expense
                    FROM transactions
                    WHERE {where_cf} AND type IN ('INCOME', 'EXPENSE')
                    GROUP BY DATE_FORMAT(transaction_date, '%%Y-%%m-%%d')
                    ORDER BY tx_date ASC
                    """,
                    tuple(base_params),
                )
                trend_rows = await cur.fetchall()

        return {
            "total_income": float(summary_row.get("total_income") or 0),
            "total_expense": float(summary_row.get("total_expense") or 0),
            "expense_count": int(summary_row.get("expense_count") or 0),
            "transaction_count": int(summary_row.get("transaction_count") or 0),
            "by_category": [
                {"category_id": r["category_id"], "total_amount": float(r["total_amount"] or 0)}
                for r in cat_rows
            ],
            "by_date": [
                {
                    "date": str(r["tx_date"]),
                    "income": float(r["income"] or 0),
                    "expense": float(r["expense"] or 0),
                }
                for r in trend_rows
            ],
        }
