import asyncio
import calendar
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

_http_client: httpx.AsyncClient | None = None
_hierarchy_cache: tuple[float, Tuple[Dict[str, List[str]], Dict[str, str]]] | None = None
_threshold_cache: Dict[str, tuple[float, int]] = {}
_CACHE_TTL_SEC = 5.0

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
        except AppError:
            raise
        except Exception:
            # Graceful degradation under NFR-03: do not block core ledger if category-service is momentarily unreachable
            pass

    @staticmethod
    async def verify_attachment_ownership(user_id: str, attachment_id: Optional[str]):
        if not attachment_id:
            return
        try:
            client = get_http_client()
            resp = await client.get(
                f"{settings.ATTACHMENT_SERVICE_URL}/api/attachments/internal/{attachment_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=3.0,
            )
            if resp.status_code == 404:
                raise AppError("ATTACHMENT_NOT_FOUND", "Tệp chứng từ đính kèm không tồn tại", status_code=404)
            if resp.status_code == 200:
                att = resp.json().get("data") or {}
                if att.get("user_id") and att.get("user_id") != user_id:
                    raise AppError("ATTACHMENT_FORBIDDEN", "Không có quyền đính kèm chứng từ của người dùng khác", status_code=403)
        except AppError:
            raise
        except Exception:
            pass

    @staticmethod
    async def create_transaction_atomic(
        user_id: str, payload: dict
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        transaction_id = str(uuid.uuid4())
        amount = Decimal(str(payload["amount"]))
        trans_type = payload["type"]
        category_id = payload.get("category_id")
        trans_date = payload.get("transaction_date") or _vn_now()
        wallet_id = payload.get("wallet_id")
        to_wallet_id = payload.get("to_wallet_id")
        attachment_id = payload.get("attachment_id")
        alerts_to_trigger = []

        if trans_type == "TRANSFER":
            if not wallet_id or not to_wallet_id:
                raise AppError("INVALID_TRANSFER", "Vui lòng chọn đầy đủ ví nguồn và ví đích cho giao dịch chuyển tiền", status_code=400)
            if wallet_id == to_wallet_id:
                raise AppError("INVALID_TRANSFER", "Ví nguồn và ví đích không được trùng nhau", status_code=400)
            category_id = None
            attachment_id = None
        else:
            to_wallet_id = None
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
                    # If wallet_id not provided, assign user's default active wallet
                    if not wallet_id:
                        await cur.execute(
                            "SELECT wallet_id FROM wallets WHERE user_id = %s AND status = 'ACTIVE' ORDER BY is_default DESC, created_at ASC LIMIT 1",
                            (user_id,),
                        )
                        def_w = await cur.fetchone()
                        if def_w:
                            wallet_id = def_w["wallet_id"]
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

                    if trans_type in ("EXPENSE", "TRANSFER"):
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
                            attachment_id, amount, type, transaction_date, note, recurring_id
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
                        ),
                    )

                    # 2. Update Wallet Balance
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

        if "category_id" in payload and payload["category_id"]:
            await FinanceRepository.verify_category_ownership(
                user_id, payload["category_id"], expected_type=payload.get("type")
            )
        if "attachment_id" in payload and payload["attachment_id"]:
            await FinanceRepository.verify_attachment_ownership(user_id, payload["attachment_id"])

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

                    locked = await FinanceRepository._lock_wallets_ordered(
                        cur,
                        user_id,
                        [old_wallet_id, old_to_wallet_id, new_wallet_id, new_to_wallet_id],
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

                    # Verify balance sufficiency after reverting old transaction
                    if new_type in ("EXPENSE", "TRANSFER") and new_wallet_id:
                        await cur.execute(
                            "SELECT balance, name FROM wallets WHERE wallet_id = %s AND user_id = %s",
                            (new_wallet_id, user_id),
                        )
                        after_revert = await cur.fetchone()
                        if after_revert and Decimal(str(after_revert["balance"])) < new_amount:
                            raise AppError(
                                "INSUFFICIENT_BALANCE",
                                f"Số dư ví '{after_revert['name']}' không đủ để cập nhật giao dịch này",
                                status_code=400,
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

                    # Revert wallet balance under deterministic lock order
                    amount = trans["amount"]
                    w_id = trans.get("wallet_id")
                    to_w_id = trans.get("to_wallet_id")
                    t_type = trans["type"]

                    await FinanceRepository._lock_wallets_ordered(cur, user_id, [w_id, to_w_id])

                    if t_type == "INCOME" and w_id:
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
                        if w_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, w_id, user_id),
                            )
                        if to_w_id:
                            await cur.execute(
                                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                                (amount, to_w_id, user_id),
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
    async def fetch_user_alert_threshold(user_id: str) -> int:
        now = time.monotonic()
        cached = _threshold_cache.get(user_id)
        if cached is not None and (now - cached[0]) < _CACHE_TTL_SEC:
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
                    _threshold_cache[user_id] = (now, val)
                    return val
        except Exception:
            pass
        return 80

    @staticmethod
    async def _reconcile_budget_alerts_atomic(
        conn,
        user_id: str,
        category_id: Optional[str],
        trans_date: Any,
        hierarchy: Optional[Tuple[Dict[str, List[str]], Dict[str, str]]] = None,
    ):
        """Remove triggered alert markers whose threshold is now above actual spending percentage."""
        date_str = trans_date.strftime("%Y-%m-%d") if isinstance(trans_date, (datetime.datetime, datetime.date)) else str(trans_date)[:10]
        children_map, parent_map = (
            hierarchy if hierarchy is not None else await FinanceRepository.fetch_category_hierarchy()
        )
        related_cat_ids = []
        if category_id:
            related_cat_ids.append(category_id)
            if category_id in parent_map:
                related_cat_ids.append(parent_map[category_id])

        async with conn.cursor(aiomysql.DictCursor) as cur:
            if related_cat_ids:
                fmt = ",".join(["%s"] * len(related_cat_ids))
                sql = f"""
                SELECT * FROM budgets 
                WHERE user_id = %s 
                  AND start_date <= %s AND end_date >= %s
                  AND (category_id IN ({fmt}) OR category_id IS NULL)
                FOR UPDATE
                """
                params = [user_id, date_str, date_str] + related_cat_ids
            else:
                sql = """
                SELECT * FROM budgets 
                WHERE user_id = %s 
                  AND start_date <= %s AND end_date >= %s
                  AND category_id IS NULL
                FOR UPDATE
                """
                params = [user_id, date_str, date_str]
            await cur.execute(sql, tuple(params))
            budgets = await cur.fetchall()

            for b in budgets:
                b_cat = b["category_id"]
                family_cat_ids = ([b_cat] + children_map.get(b_cat, [])) if b_cat else []
                spent = await FinanceRepository._get_spent_for_cats(
                    cur, user_id, family_cat_ids, b["start_date"], b["end_date"]
                )
                limit = Decimal(str(b["amount_limit"]))
                pct = float((spent / limit) * 100) if limit > 0 else 0.0
                await cur.execute(
                    "DELETE FROM budget_alerts WHERE budget_id = %s AND threshold_percent > %s",
                    (b["budget_id"], int(pct)),
                )

    @staticmethod
    async def _check_and_update_budgets_atomic(
        conn,
        user_id: str,
        category_id: Optional[str],
        trans_date: datetime.datetime,
        hierarchy: Optional[Tuple[Dict[str, List[str]], Dict[str, str]]] = None,
        alert_threshold: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        alerts = []
        date_str = trans_date.strftime("%Y-%m-%d") if isinstance(trans_date, (datetime.datetime, datetime.date)) else str(trans_date)[:10]

        if hierarchy is not None:
            children_map, parent_map = hierarchy
        else:
            children_map, parent_map = await FinanceRepository.fetch_category_hierarchy()
        if alert_threshold is None:
            alert_threshold = await FinanceRepository.fetch_user_alert_threshold(user_id)
        related_cat_ids = []
        if category_id:
            related_cat_ids.append(category_id)
            if category_id in parent_map:
                related_cat_ids.append(parent_map[category_id])

        async with conn.cursor(aiomysql.DictCursor) as cur:
            if related_cat_ids:
                fmt = ",".join(["%s"] * len(related_cat_ids))
                sql = f"""
                SELECT * FROM budgets 
                WHERE user_id = %s 
                  AND start_date <= %s AND end_date >= %s
                  AND (category_id IN ({fmt}) OR category_id IS NULL)
                FOR UPDATE
                """
                params = [user_id, date_str, date_str] + related_cat_ids
            else:
                sql = """
                SELECT * FROM budgets 
                WHERE user_id = %s 
                  AND start_date <= %s AND end_date >= %s
                  AND category_id IS NULL
                FOR UPDATE
                """
                params = [user_id, date_str, date_str]
            await cur.execute(sql, tuple(params))
            budgets = await cur.fetchall()

            for b in budgets:
                b_cat = b["category_id"]
                family_cat_ids = ([b_cat] + children_map.get(b_cat, [])) if b_cat else []
                spent = await FinanceRepository._get_spent_for_cats(
                    cur, user_id, family_cat_ids, b["start_date"], b["end_date"]
                )
                
                limit = Decimal(str(b["amount_limit"]))
                pct = float((spent / limit) * 100) if limit > 0 else 0.0

                # Check user-configured early alert threshold + 90% (BR-07) + 100% hard limit
                await cur.execute(
                    "SELECT threshold_percent FROM budget_alerts WHERE budget_id = %s",
                    (b["budget_id"],),
                )
                triggered = {r["threshold_percent"] for r in await cur.fetchall()}

                candidate_thresholds = sorted({alert_threshold, *( [90] if alert_threshold < 90 else [] ), *( [100] if alert_threshold < 100 else [] )})

                highest_new_threshold = None
                for th in candidate_thresholds:
                    if pct >= th and th not in triggered:
                        await cur.execute(
                            "INSERT IGNORE INTO budget_alerts (budget_id, threshold_percent) VALUES (%s, %s)",
                            (b["budget_id"], th),
                        )
                        highest_new_threshold = th

                if highest_new_threshold is not None:
                    alerts.append({
                        "user_id": user_id,
                        "budget_id": b["budget_id"],
                        "category_id": b["category_id"],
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
    async def list_budgets(user_id: str) -> List[Dict[str, Any]]:
        children_map, _ = await FinanceRepository.fetch_category_hierarchy()

        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM budgets WHERE user_id = %s ORDER BY start_date DESC",
                    (user_id,),
                )
                budgets = await cur.fetchall()
                if not budgets:
                    return []

                min_start = min(b["start_date"] for b in budgets)
                max_end = max(b["end_date"] for b in budgets)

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

                for b in budgets:
                    b_cat = b["category_id"]
                    b_start = b["start_date"]
                    b_end = b["end_date"]
                    family_set = set([b_cat] + children_map.get(b_cat, [])) if b_cat else None

                    spent = Decimal(0)
                    for r in expense_rows:
                        tx_d = r["tx_date"]
                        if b_start <= tx_d <= b_end:
                            if family_set is None or r["category_id"] in family_set:
                                spent += Decimal(str(r["total_spent"]))

                    limit = Decimal(str(b["amount_limit"]))
                    b["spent_amount"] = spent
                    b["remaining_amount"] = max(Decimal(0), limit - spent)
                    b["percentage"] = round(float((spent / limit) * 100), 2) if limit > 0 else 0.0

                return budgets

    @staticmethod
    async def _assert_no_budget_overlap(
        cur,
        user_id: str,
        category_id: Optional[str],
        start_date: Any,
        end_date: Any,
        exclude_budget_id: Optional[str] = None,
    ):
        clauses = ["user_id = %s", "start_date <= %s", "end_date >= %s"]
        params: List[Any] = [user_id, end_date, start_date]
        if category_id:
            clauses.append("category_id = %s")
            params.append(category_id)
        else:
            clauses.append("category_id IS NULL")
        if exclude_budget_id:
            clauses.append("budget_id != %s")
            params.append(exclude_budget_id)
        sql = f"SELECT budget_id FROM budgets WHERE {' AND '.join(clauses)} LIMIT 1 FOR UPDATE"
        await cur.execute(sql, tuple(params))
        dup = await cur.fetchone()
        if dup:
            raise AppError(
                "BUDGET_OVERLAP",
                "Đã tồn tại ngân sách trùng danh mục và chồng lấn khoảng thời gian này",
                status_code=409,
            )

    @staticmethod
    async def create_budget(user_id: str, payload: dict) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        budget_id = str(uuid.uuid4())
        if payload["end_date"] < payload["start_date"]:
            raise AppError("INVALID_BUDGET_DATES", "Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu", status_code=400)
        await FinanceRepository.verify_category_ownership(user_id, payload.get("category_id"), expected_type="EXPENSE")
        category_hierarchy = await FinanceRepository.fetch_category_hierarchy()
        alert_threshold = await FinanceRepository.fetch_user_alert_threshold(user_id)
        alerts: List[Dict[str, Any]] = []

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await FinanceRepository._assert_no_budget_overlap(
                        cur,
                        user_id=user_id,
                        category_id=payload.get("category_id"),
                        start_date=payload["start_date"],
                        end_date=payload["end_date"],
                    )
                    await cur.execute(
                        """
                        INSERT INTO budgets (
                            budget_id, user_id, category_id, amount_limit, period, start_date, end_date
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            budget_id,
                            user_id,
                            payload.get("category_id"),
                            payload["amount_limit"],
                            payload.get("period", "MONTH"),
                            payload["start_date"],
                            payload["end_date"],
                        ),
                    )
                today = _vn_today()
                if payload["start_date"] <= today <= payload["end_date"]:
                    alerts = await FinanceRepository._check_and_update_budgets_atomic(
                        conn,
                        user_id=user_id,
                        category_id=payload.get("category_id"),
                        trans_date=today,
                        hierarchy=category_hierarchy,
                        alert_threshold=alert_threshold,
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

        return await FinanceRepository.get_budget(budget_id, user_id), alerts

    @staticmethod
    async def update_budget(budget_id: str, user_id: str, payload: dict) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        existing = await FinanceRepository.get_budget(budget_id, user_id)
        if not existing:
            raise AppError("BUDGET_NOT_FOUND", "Không tìm thấy ngân sách cần cập nhật", status_code=404)

        updated_cat = payload.get("category_id") if "category_id" in payload else existing["category_id"]
        updated_start = payload.get("start_date") or existing["start_date"]
        updated_end = payload.get("end_date") or existing["end_date"]
        if updated_end < updated_start:
            raise AppError("INVALID_BUDGET_DATES", "Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu", status_code=400)
        if "category_id" in payload and payload["category_id"]:
            await FinanceRepository.verify_category_ownership(user_id, payload["category_id"], expected_type="EXPENSE")

        updates = []
        params = []
        if "category_id" in payload:
            updates.append("category_id = %s")
            params.append(payload["category_id"])
        if "amount_limit" in payload and payload["amount_limit"] is not None:
            updates.append("amount_limit = %s")
            params.append(payload["amount_limit"])
        if "period" in payload and payload["period"]:
            updates.append("period = %s")
            params.append(payload["period"])
        if "start_date" in payload and payload["start_date"]:
            updates.append("start_date = %s")
            params.append(payload["start_date"])
        if "end_date" in payload and payload["end_date"]:
            updates.append("end_date = %s")
            params.append(payload["end_date"])

        alerts: List[Dict[str, Any]] = []
        if updates:
            category_hierarchy = await FinanceRepository.fetch_category_hierarchy()
            alert_threshold = await FinanceRepository.fetch_user_alert_threshold(user_id)

            params.extend([budget_id, user_id])
            sql = f"UPDATE budgets SET {', '.join(updates)} WHERE budget_id = %s AND user_id = %s"
            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(aiomysql.DictCursor) as cur:
                        await FinanceRepository._assert_no_budget_overlap(
                            cur,
                            user_id=user_id,
                            category_id=updated_cat,
                            start_date=updated_start,
                            end_date=updated_end,
                            exclude_budget_id=budget_id,
                        )
                        await cur.execute(sql, tuple(params))
                    await FinanceRepository._reconcile_budget_alerts_atomic(
                        conn,
                        user_id,
                        updated_cat,
                        updated_start,
                        hierarchy=category_hierarchy,
                    )
                    today = _vn_today()
                    if updated_start <= today <= updated_end:
                        alerts = await FinanceRepository._check_and_update_budgets_atomic(
                            conn,
                            user_id=user_id,
                            category_id=updated_cat,
                            trans_date=today,
                            hierarchy=category_hierarchy,
                            alert_threshold=alert_threshold,
                        )
                    await conn.commit()
                except Exception as e:
                    await conn.rollback()
                    raise e

        return await FinanceRepository.get_budget(budget_id, user_id), alerts

    @staticmethod
    async def delete_budget(budget_id: str, user_id: str):
        existing = await FinanceRepository.get_budget(budget_id, user_id)
        if not existing:
            raise AppError("BUDGET_NOT_FOUND", "Không tìm thấy ngân sách cần xóa", status_code=404)

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute("DELETE FROM budgets WHERE budget_id = %s AND user_id = %s", (budget_id, user_id))
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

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
        if "category_id" in payload and payload["category_id"]:
            await FinanceRepository.verify_category_ownership(user_id, payload["category_id"], expected_type=payload.get("type"))
        allowed = ["wallet_id", "category_id", "amount", "type", "frequency", "next_run_date", "note", "is_active"]
        updates = []
        params: List[Any] = []
        for field in allowed:
            if field in payload and (payload[field] is not None or field == "wallet_id"):
                updates.append(f"{field} = %s")
                params.append(payload[field])
        if "next_run_date" in payload and payload["next_run_date"] is not None:
            nd = payload["next_run_date"]
            if isinstance(nd, datetime.date):
                updates.append("anchor_day = %s")
                params.append(nd.day)
        if not updates:
            return None
        params.extend([recurring_id, user_id])
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if payload.get("wallet_id"):
                    await cur.execute(
                        "SELECT wallet_id FROM wallets WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE'",
                        (payload["wallet_id"], user_id),
                    )
                    if not await cur.fetchone():
                        raise AppError("WALLET_NOT_FOUND", "Ví chỉ định không tồn tại hoặc đã lưu trữ", status_code=404)
                await cur.execute(
                    "SELECT recurring_id FROM recurring_rules WHERE recurring_id = %s AND user_id = %s",
                    (recurring_id, user_id),
                )
                if not await cur.fetchone():
                    return None
                await cur.execute(
                    f"UPDATE recurring_rules SET {', '.join(updates)} WHERE recurring_id = %s AND user_id = %s",
                    tuple(params),
                )
                await cur.execute(
                    "SELECT * FROM recurring_rules WHERE recurring_id = %s AND user_id = %s",
                    (recurring_id, user_id),
                )
                return await cur.fetchone()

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
                    last_trans_date = now_dt
                    for run_d in due_dates:
                        if trans_type == "EXPENSE" and cur_balance < amount:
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
                        return 0, [], None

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

                    await cur.execute(
                        "UPDATE recurring_rules SET next_run_date = %s, anchor_day = COALESCE(anchor_day, %s) WHERE recurring_id = %s",
                        (cursor_date, anchor_day, recurring_id),
                    )

                await conn.commit()
                meta = {
                    "user_id": r_user_id,
                    "amount": float(amount * generated),
                    "type": trans_type,
                    "note": rule.get("note") or "",
                    "category_id": category_id,
                    "wallet_name": target_wallet.get("name") or "Ví mặc định",
                    "generated_count": generated,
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
    async def archive_wallet(wallet_id: str, user_id: str) -> bool:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # Khoá dòng ví để tránh 2 request lưu trữ/ghi đồng thời trên cùng ví
                    await cur.execute(
                        "SELECT wallet_id FROM wallets WHERE wallet_id = %s AND user_id = %s FOR UPDATE",
                        (wallet_id, user_id),
                    )
                    existing = await cur.fetchone()
                    if not existing:
                        await conn.rollback()
                        return False
                    # Bỏ cờ mặc định để không còn ví mặc định nằm trong trạng thái lưu trữ
                    await cur.execute(
                        "UPDATE wallets SET status = 'ARCHIVED', is_default = FALSE WHERE wallet_id = %s AND user_id = %s",
                        (wallet_id, user_id),
                    )
                await conn.commit()
                return True
            except Exception as e:
                await conn.rollback()
                raise e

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
    async def create_transfer_atomic(
        user_id: str, from_wallet_id: str, to_wallet_id: str, amount: Decimal, note: str, trans_date: datetime.datetime
    ) -> Dict[str, Any]:
        if from_wallet_id == to_wallet_id:
            raise AppError("INVALID_TRANSFER", "Ví nguồn và ví đích không được trùng nhau", status_code=400)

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

                    # Deduct from from_wallet, add to to_wallet
                    await cur.execute(
                        "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                        (amount, from_wallet_id, user_id),
                    )
                    await cur.execute(
                        "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                        (amount, to_wallet_id, user_id),
                    )

                    # Insert transfer transaction record
                    transfer_note = note or f"Chuyển tiền: {from_w['name']} -> {to_w['name']}"
                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            amount, type, transaction_date, note, status
                        ) VALUES (%s, %s, NULL, %s, %s, %s, 'TRANSFER', %s, %s, 'COMPLETED')
                        """,
                        (transaction_id, user_id, from_wallet_id, to_wallet_id, amount, trans_date, transfer_note),
                    )
                await conn.commit()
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

                await cur.execute("SELECT COUNT(*) AS active_budgets FROM budgets WHERE end_date >= CURDATE()")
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
                    "SELECT category_id, COUNT(*) AS cnt FROM budgets WHERE category_id IS NOT NULL GROUP BY category_id",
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
