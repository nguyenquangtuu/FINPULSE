import uuid
import json
import time
import asyncio
import calendar
import datetime
from typing import Optional, List, Dict, Any, Tuple, Set
from decimal import Decimal
import aiomysql
import pymysql
import httpx
from app.core.database import db_pool
from app.core.config import settings
from app.core.errors import AppError

_http_client: Optional[httpx.AsyncClient] = None
_cat_cache_lock = asyncio.Lock()
_cat_cache: Tuple[float, Dict[str, List[str]], Dict[str, str]] = (0.0, {}, {})
_CAT_CACHE_TTL_SECONDS = 60.0


def get_http_client() -> httpx.AsyncClient:
    """Return a shared pooled AsyncClient for internal service calls."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(4.0, connect=2.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _http_client


async def close_http_client() -> None:
    """Close shared AsyncClient during service shutdown."""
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
        require_active_ids: Optional[Set[str]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Lock user wallets in canonical ascending wallet_id order to prevent deadlocks."""
        unique_ids = sorted({w for w in wallet_ids if w})
        if not unique_ids:
            return {}
        fmt = ",".join(["%s"] * len(unique_ids))
        await cur.execute(
            f"SELECT * FROM wallets WHERE user_id = %s AND wallet_id IN ({fmt}) ORDER BY wallet_id ASC FOR UPDATE",
            tuple([user_id] + unique_ids),
        )
        rows = await cur.fetchall()
        locked = {row["wallet_id"]: row for row in rows}
        for wid in unique_ids:
            if wid not in locked:
                raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví hoặc không có quyền thao tác", status_code=404)
            if require_active_ids and wid in require_active_ids and locked[wid].get("status") != "ACTIVE":
                raise AppError("WALLET_INACTIVE", "Ví đang bị khóa hoặc ngừng hoạt động", status_code=400)
        return locked

    @staticmethod
    async def _apply_wallet_delta(
        cur,
        user_id: str,
        trans_type: str,
        amount: Decimal,
        wallet_id: Optional[str],
        to_wallet_id: Optional[str],
        revert: bool = False,
    ) -> None:
        """Apply or revert balance mutations for INCOME, EXPENSE, and TRANSFER."""
        sign = Decimal("-1") if revert else Decimal("1")
        if trans_type == "INCOME" and wallet_id:
            await cur.execute(
                "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                (amount * sign, wallet_id, user_id),
            )
        elif trans_type == "EXPENSE" and wallet_id:
            await cur.execute(
                "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                (amount * sign, wallet_id, user_id),
            )
        elif trans_type == "TRANSFER":
            if wallet_id:
                await cur.execute(
                    "UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s AND user_id = %s",
                    (amount * sign, wallet_id, user_id),
                )
            if to_wallet_id:
                await cur.execute(
                    "UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s AND user_id = %s",
                    (amount * sign, to_wallet_id, user_id),
                )

    @staticmethod
    async def _get_by_idempotency_key(user_id: str, idempotency_key: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM transactions WHERE user_id = %s AND idempotency_key = %s",
                    (user_id, idempotency_key),
                )
                return await cur.fetchone()

    @staticmethod
    async def _get_by_external_tx(user_id: str, external_tx_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM transactions WHERE user_id = %s AND source = 'SEPAY_BANKHUB' AND external_tx_id = %s",
                    (user_id, external_tx_id),
                )
                return await cur.fetchone()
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
        trans_type: Optional[str] = None,
        wallet_id: Optional[str] = None,
        source: Optional[str] = None,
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
        if trans_type:
            where_clauses.append("type = %s")
            params.append(trans_type)
        if wallet_id:
            where_clauses.append("(wallet_id = %s OR to_wallet_id = %s)")
            params.extend([wallet_id, wallet_id])
        if source:
            where_clauses.append("source = %s")
            params.append(source)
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
    async def create_transaction_atomic(
        user_id: str, payload: dict
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        transaction_id = str(uuid.uuid4())
        amount = Decimal(str(payload["amount"]))
        trans_type = payload["type"]
        category_id = payload.get("category_id")
        trans_date = payload.get("transaction_date") or datetime.datetime.now()
        wallet_id = payload.get("wallet_id")
        to_wallet_id = payload.get("to_wallet_id")
        idempotency_key = payload.get("idempotency_key")
        alerts_to_trigger: List[Dict[str, Any]] = []

        if idempotency_key:
            existing = await FinanceRepository._get_by_idempotency_key(user_id, idempotency_key)
            if existing:
                return existing, []

        if trans_type == "TRANSFER" and wallet_id and to_wallet_id and wallet_id == to_wallet_id:
            raise AppError("INVALID_TRANSFER", "Ví nguồn và ví đích không được trùng nhau", status_code=400)

        # Fetch category hierarchy outside DB transaction (with TTL cache)
        hierarchy = (
            await FinanceRepository.fetch_category_hierarchy()
            if trans_type == "EXPENSE" and category_id
            else ({}, {})
        )

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # Resolve user's default wallet if wallet_id not provided
                    if not wallet_id:
                        await cur.execute(
                            "SELECT wallet_id FROM wallets WHERE user_id = %s AND status = 'ACTIVE' ORDER BY is_default DESC LIMIT 1",
                            (user_id,),
                        )
                        def_w = await cur.fetchone()
                        if def_w:
                            wallet_id = def_w["wallet_id"]

                    # Global lock order 1: lock involved wallets in ascending wallet_id order
                    req_wallets = [w for w in (wallet_id, to_wallet_id) if w]
                    await FinanceRepository._lock_wallets_ordered(
                        cur, user_id, req_wallets, require_active_ids=set(req_wallets)
                    )

                    # Re-check idempotency key after acquiring wallet lock
                    if idempotency_key:
                        await cur.execute(
                            "SELECT * FROM transactions WHERE user_id = %s AND idempotency_key = %s",
                            (user_id, idempotency_key),
                        )
                        existing_tx = await cur.fetchone()
                        if existing_tx:
                            await conn.rollback()
                            return existing_tx, []

                    # 2. Insert Transaction
                    tx_source = payload.get("source") or ("RECURRING" if payload.get("is_recurring") else "MANUAL")
                    raw_data = payload.get("external_raw_data")
                    raw_json = json.dumps(raw_data, ensure_ascii=False, default=str) if raw_data is not None else None
                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            attachment_id, amount, type, transaction_date, note, is_recurring, recurring_id,
                            source, external_tx_id, external_raw_data, idempotency_key
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            transaction_id,
                            user_id,
                            category_id,
                            wallet_id,
                            to_wallet_id,
                            payload.get("attachment_id"),
                            amount,
                            trans_type,
                            trans_date,
                            payload.get("note", ""),
                            payload.get("is_recurring", False),
                            payload.get("recurring_id"),
                            tx_source,
                            payload.get("external_tx_id"),
                            raw_json,
                            idempotency_key,
                        ),
                    )

                    # 3. Update Wallet Balance
                    await FinanceRepository._apply_wallet_delta(
                        cur, user_id, trans_type, amount, wallet_id, to_wallet_id, revert=False
                    )

                    # 4. In-DB Budget Recalculation if it is an EXPENSE
                    if trans_type == "EXPENSE" and category_id:
                        alerts_to_trigger = await FinanceRepository._check_and_update_budgets_atomic(
                            conn, user_id, category_id, trans_date, hierarchy=hierarchy
                        )

                await conn.commit()
            except pymysql.err.IntegrityError as ie:
                await conn.rollback()
                if ie.args and ie.args[0] == 1062 and idempotency_key:
                    existing_tx = await FinanceRepository._get_by_idempotency_key(user_id, idempotency_key)
                    if existing_tx:
                        return existing_tx, []
                raise ie
            except Exception as e:
                await conn.rollback()
                raise e

        created = await FinanceRepository.get_transaction(transaction_id, user_id)
        return created, alerts_to_trigger

    @staticmethod
    async def update_transaction_atomic(
        transaction_id: str, user_id: str, payload: dict
    ) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
        alerts_to_trigger: List[Dict[str, Any]] = []
        hierarchy = await FinanceRepository.fetch_category_hierarchy()

        for _attempt in range(2):
            pre_tx = await FinanceRepository.get_transaction(transaction_id, user_id)
            if not pre_tx:
                return None, []

            candidate_wallets = [
                pre_tx.get("wallet_id"),
                pre_tx.get("to_wallet_id"),
                payload.get("wallet_id"),
                payload.get("to_wallet_id"),
            ]
            new_explicit_wallets = {w for w in (payload.get("wallet_id"), payload.get("to_wallet_id")) if w}

            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(aiomysql.DictCursor) as cur:
                        # Global lock order 1: lock candidate wallets in ascending order FIRST
                        locked_wallets = await FinanceRepository._lock_wallets_ordered(
                            cur, user_id, candidate_wallets, require_active_ids=new_explicit_wallets
                        )

                        # Global lock order 2: lock transaction row
                        await cur.execute(
                            "SELECT * FROM transactions WHERE transaction_id = %s AND user_id = %s FOR UPDATE",
                            (transaction_id, user_id),
                        )
                        trans = await cur.fetchone()
                        if not trans:
                            await conn.rollback()
                            return None, []

                        actual_old_wallets = {w for w in (trans.get("wallet_id"), trans.get("to_wallet_id")) if w}
                        if not actual_old_wallets.issubset(locked_wallets.keys()):
                            # Concurrent update changed wallets; release locks and retry in canonical order
                            await conn.rollback()
                            continue

                        old_type = trans["type"]
                        old_amount = trans["amount"]
                        old_wallet_id = trans["wallet_id"]
                        old_to_wallet_id = trans["to_wallet_id"]
                        old_cat = trans.get("category_id")
                        old_date = trans.get("transaction_date")

                        # Revert old wallet balance
                        await FinanceRepository._apply_wallet_delta(
                            cur, user_id, old_type, old_amount, old_wallet_id, old_to_wallet_id, revert=True
                        )

                        # Compute new fields
                        new_type = payload.get("type", old_type)
                        new_amount = (
                            Decimal(str(payload["amount"]))
                            if "amount" in payload and payload["amount"] is not None
                            else old_amount
                        )
                        new_wallet_id = payload.get("wallet_id", old_wallet_id)
                        new_to_wallet_id = payload.get("to_wallet_id", old_to_wallet_id)

                        # Apply new wallet balance
                        await FinanceRepository._apply_wallet_delta(
                            cur, user_id, new_type, new_amount, new_wallet_id, new_to_wallet_id, revert=False
                        )

                        updates = []
                        params = []
                        for field in ["category_id", "wallet_id", "to_wallet_id", "attachment_id", "amount", "type", "transaction_date", "note"]:
                            if field in payload and payload[field] is not None:
                                updates.append(f"{field} = %s")
                                params.append(payload[field])

                        if updates:
                            params.extend([transaction_id, user_id])
                            sql = f"UPDATE transactions SET {', '.join(updates)} WHERE transaction_id = %s AND user_id = %s"
                            await cur.execute(sql, tuple(params))

                        # Global lock order 3: recalculate affected budgets
                        final_cat = payload.get("category_id", old_cat)
                        final_date = payload.get("transaction_date", old_date)
                        if old_type == "EXPENSE" and old_cat and (old_cat != final_cat or old_date != final_date or new_type != "EXPENSE"):
                            await FinanceRepository._check_and_update_budgets_atomic(
                                conn, user_id, old_cat, old_date, hierarchy=hierarchy, reset_alerts=True
                            )
                        if new_type == "EXPENSE" and final_cat:
                            alerts_to_trigger = await FinanceRepository._check_and_update_budgets_atomic(
                                conn, user_id, final_cat, final_date, hierarchy=hierarchy, reset_alerts=True
                            )

                    await conn.commit()
                    break
                except Exception as e:
                    await conn.rollback()
                    raise e

        updated = await FinanceRepository.get_transaction(transaction_id, user_id)
        return updated, alerts_to_trigger

    @staticmethod
    async def delete_transaction_atomic(transaction_id: str, user_id: str) -> bool:
        hierarchy = await FinanceRepository.fetch_category_hierarchy()

        for _attempt in range(2):
            pre_tx = await FinanceRepository.get_transaction(transaction_id, user_id)
            if not pre_tx:
                return False

            candidate_wallets = [pre_tx.get("wallet_id"), pre_tx.get("to_wallet_id")]
            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(aiomysql.DictCursor) as cur:
                        # Global lock order 1: lock wallets first
                        locked_wallets = await FinanceRepository._lock_wallets_ordered(
                            cur, user_id, candidate_wallets
                        )

                        # Global lock order 2: lock transaction row
                        await cur.execute(
                            "SELECT * FROM transactions WHERE transaction_id = %s AND user_id = %s FOR UPDATE",
                            (transaction_id, user_id),
                        )
                        trans = await cur.fetchone()
                        if not trans:
                            await conn.rollback()
                            return False

                        actual_wallets = {w for w in (trans.get("wallet_id"), trans.get("to_wallet_id")) if w}
                        if not actual_wallets.issubset(locked_wallets.keys()):
                            await conn.rollback()
                            continue

                        await FinanceRepository._apply_wallet_delta(
                            cur,
                            user_id,
                            trans["type"],
                            trans["amount"],
                            trans.get("wallet_id"),
                            trans.get("to_wallet_id"),
                            revert=True,
                        )

                        await cur.execute(
                            "DELETE FROM transactions WHERE transaction_id = %s AND user_id = %s",
                            (transaction_id, user_id),
                        )

                        # Global lock order 3: recalculate affected budgets when deleting an expense
                        if trans["type"] == "EXPENSE" and trans.get("category_id"):
                            await FinanceRepository._check_and_update_budgets_atomic(
                                conn,
                                user_id,
                                trans["category_id"],
                                trans["transaction_date"],
                                hierarchy=hierarchy,
                                reset_alerts=True,
                            )

                    await conn.commit()
                    return True
                except Exception as e:
                    await conn.rollback()
                    raise e

        return False

    # --- CATEGORY HIERARCHY HELPER ---
    @staticmethod
    async def fetch_category_hierarchy() -> Tuple[Dict[str, List[str]], Dict[str, str]]:
        global _cat_cache
        now = time.monotonic()
        cached_at, cached_children, cached_parent = _cat_cache
        if now - cached_at < _CAT_CACHE_TTL_SECONDS and (cached_children or cached_parent):
            return cached_children, cached_parent

        async with _cat_cache_lock:
            now = time.monotonic()
            cached_at, cached_children, cached_parent = _cat_cache
            if now - cached_at < _CAT_CACHE_TTL_SECONDS and (cached_children or cached_parent):
                return cached_children, cached_parent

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
                            children_map.setdefault(pid, []).append(cid)
                    _cat_cache = (time.monotonic(), children_map, parent_map)
                    return children_map, parent_map
            except Exception:
                pass
            return cached_children, cached_parent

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
                  AND transaction_date >= %s AND transaction_date <= %s
                """,
                (user_id, f"{start_date} 00:00:00", f"{end_date} 23:59:59"),
            )
        row = await cur.fetchone()
        return Decimal(str(row["total_spent"]))

    # --- BUDGETS ---
    @staticmethod
    async def _check_and_update_budgets_atomic(
        conn,
        user_id: str,
        category_id: str,
        trans_date: datetime.datetime,
        hierarchy: Optional[Tuple[Dict[str, List[str]], Dict[str, str]]] = None,
        reset_alerts: bool = False,
    ) -> List[Dict[str, Any]]:
        alerts = []
        date_str = trans_date.strftime("%Y-%m-%d") if isinstance(trans_date, (datetime.datetime, datetime.date)) else str(trans_date)[:10]

        children_map, parent_map = hierarchy if hierarchy is not None else await FinanceRepository.fetch_category_hierarchy()
        related_cat_ids = [category_id]
        if category_id in parent_map:
            related_cat_ids.append(parent_map[category_id])

        async with conn.cursor(aiomysql.DictCursor) as cur:
            fmt = ",".join(["%s"] * len(related_cat_ids))
            sql = f"""
            SELECT * FROM budgets 
            WHERE user_id = %s 
              AND start_date <= %s AND end_date >= %s
              AND (category_id IN ({fmt}) OR category_id IS NULL)
            ORDER BY budget_id ASC
            FOR UPDATE
            """
            params = [user_id, date_str, date_str] + related_cat_ids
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

                hit_100 = pct >= 100
                hit_90 = pct >= 90
                hit_80 = pct >= 80

                # Check newly crossed thresholds (80%, 90%, 100%)
                threshold_to_alert = None
                if hit_100 and not b["alert_threshold_100"]:
                    threshold_to_alert = 100
                elif hit_90 and not b["alert_threshold_90"]:
                    threshold_to_alert = 90
                elif hit_80 and not b["alert_threshold_80"]:
                    threshold_to_alert = 80

                if reset_alerts:
                    new_100, new_90, new_80 = hit_100, hit_90, hit_80
                else:
                    new_100 = bool(b["alert_threshold_100"] or hit_100)
                    new_90 = bool(b["alert_threshold_90"] or hit_90)
                    new_80 = bool(b["alert_threshold_80"] or hit_80)

                if (
                    new_100 != bool(b["alert_threshold_100"])
                    or new_90 != bool(b["alert_threshold_90"])
                    or new_80 != bool(b["alert_threshold_80"])
                ):
                    await cur.execute(
                        """
                        UPDATE budgets
                        SET alert_threshold_100 = %s, alert_threshold_90 = %s, alert_threshold_80 = %s
                        WHERE budget_id = %s
                        """,
                        (new_100, new_90, new_80, b["budget_id"]),
                    )

                if threshold_to_alert:
                    alerts.append({
                        "user_id": user_id,
                        "budget_id": b["budget_id"],
                        "category_id": b["category_id"],
                        "threshold": threshold_to_alert,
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

                # Calculate real-time consumption for each budget (including child categories)
                for b in budgets:
                    b_cat = b["category_id"]
                    family_cat_ids = ([b_cat] + children_map.get(b_cat, [])) if b_cat else []
                    spent = await FinanceRepository._get_spent_for_cats(
                        cur, user_id, family_cat_ids, b["start_date"], b["end_date"]
                    )
                    limit = Decimal(str(b["amount_limit"]))
                    b["spent_amount"] = spent
                    b["remaining_amount"] = max(Decimal(0), limit - spent)
                    b["percentage"] = round(float((spent / limit) * 100), 2) if limit > 0 else 0.0

                return budgets

    @staticmethod
    async def create_budget(user_id: str, payload: dict) -> Dict[str, Any]:
        budget_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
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
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

        return await FinanceRepository.get_budget(budget_id, user_id)

    @staticmethod
    async def update_budget(budget_id: str, user_id: str, payload: dict) -> Dict[str, Any]:
        existing = await FinanceRepository.get_budget(budget_id, user_id)
        if not existing:
            raise AppError("BUDGET_NOT_FOUND", "Không tìm thấy ngân sách cần cập nhật", status_code=404)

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

        if updates:
            params.extend([budget_id, user_id])
            sql = f"UPDATE budgets SET {', '.join(updates)} WHERE budget_id = %s AND user_id = %s"
            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor() as cur:
                        await cur.execute(sql, tuple(params))
                    await conn.commit()
                except Exception as e:
                    await conn.rollback()
                    raise e

        return await FinanceRepository.get_budget(budget_id, user_id)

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
    def _calc_next_run_date(cur_next: datetime.date, freq: str) -> datetime.date:
        if freq == "DAILY":
            return cur_next + datetime.timedelta(days=1)
        if freq == "WEEKLY":
            return cur_next + datetime.timedelta(weeks=1)
        if freq == "MONTHLY":
            month = cur_next.month % 12 + 1
            year = cur_next.year + (cur_next.month // 12)
            max_days = calendar.monthrange(year, month)[1]
            return datetime.date(year, month, min(cur_next.day, max_days))
        return cur_next + datetime.timedelta(days=1)

    @staticmethod
    async def get_recurring_rule(recurring_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM recurring_rules WHERE recurring_id = %s AND user_id = %s",
                    (recurring_id, user_id),
                )
                return await cur.fetchone()

    @staticmethod
    async def list_recurring_rules(user_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM recurring_rules WHERE user_id = %s ORDER BY is_active DESC, next_run_date ASC, created_at DESC",
                    (user_id,),
                )
                return await cur.fetchall()

    @staticmethod
    async def create_recurring_rule(user_id: str, payload: dict) -> Dict[str, Any]:
        recurring_id = str(uuid.uuid4())
        wallet_id = payload.get("wallet_id") or None
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    if wallet_id:
                        await FinanceRepository._lock_wallets_ordered(
                            cur, user_id, [wallet_id], require_active_ids={wallet_id}
                        )
                    await cur.execute(
                        """
                        INSERT INTO recurring_rules (
                            recurring_id, user_id, category_id, wallet_id, amount, type, note, frequency, next_run_date, is_active
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                        """,
                        (
                            recurring_id,
                            user_id,
                            payload["category_id"],
                            wallet_id,
                            Decimal(str(payload["amount"])),
                            payload["type"],
                            payload.get("note") or "",
                            payload["frequency"],
                            payload["next_run_date"],
                        ),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await FinanceRepository.get_recurring_rule(recurring_id, user_id)

    @staticmethod
    async def update_recurring_rule(recurring_id: str, user_id: str, payload: dict) -> Optional[Dict[str, Any]]:
        existing = await FinanceRepository.get_recurring_rule(recurring_id, user_id)
        if not existing:
            return None

        updates = []
        params = []
        for field in ("category_id", "amount", "type", "frequency", "next_run_date", "note", "is_active"):
            if field in payload and payload[field] is not None:
                updates.append(f"{field} = %s")
                params.append(Decimal(str(payload[field])) if field == "amount" else payload[field])
        if "wallet_id" in payload:
            updates.append("wallet_id = %s")
            params.append(payload["wallet_id"] or None)

        if updates:
            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(aiomysql.DictCursor) as cur:
                        if payload.get("wallet_id"):
                            await FinanceRepository._lock_wallets_ordered(
                                cur, user_id, [payload["wallet_id"]], require_active_ids={payload["wallet_id"]}
                            )
                        params.extend([recurring_id, user_id])
                        await cur.execute(
                            f"UPDATE recurring_rules SET {', '.join(updates)} WHERE recurring_id = %s AND user_id = %s",
                            tuple(params),
                        )
                    await conn.commit()
                except Exception as e:
                    await conn.rollback()
                    raise e
        return await FinanceRepository.get_recurring_rule(recurring_id, user_id)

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
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if user_id:
                    await cur.execute(
                        "SELECT * FROM recurring_rules WHERE is_active = TRUE AND next_run_date <= CURDATE() AND user_id = %s",
                        (user_id,),
                    )
                else:
                    await cur.execute(
                        "SELECT * FROM recurring_rules WHERE is_active = TRUE AND next_run_date <= CURDATE()"
                    )
                return await cur.fetchall()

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

    @staticmethod
    async def execute_due_recurring_atomic(
        user_id: Optional[str] = None,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """Claim due recurring rules via FOR UPDATE SKIP LOCKED and execute each atomically."""
        hierarchy = await FinanceRepository.fetch_category_hierarchy()
        executed_count = 0
        all_alerts: List[Dict[str, Any]] = []

        while True:
            async with db_pool.acquire() as conn:
                await conn.begin()
                try:
                    async with conn.cursor(aiomysql.DictCursor) as cur:
                        if user_id:
                            await cur.execute(
                                """
                                SELECT * FROM recurring_rules
                                WHERE is_active = TRUE AND next_run_date <= CURDATE() AND user_id = %s
                                ORDER BY recurring_id ASC
                                LIMIT 1
                                FOR UPDATE SKIP LOCKED
                                """,
                                (user_id,),
                            )
                        else:
                            await cur.execute(
                                """
                                SELECT * FROM recurring_rules
                                WHERE is_active = TRUE AND next_run_date <= CURDATE()
                                ORDER BY recurring_id ASC
                                LIMIT 1
                                FOR UPDATE SKIP LOCKED
                                """
                            )
                        rule = await cur.fetchone()
                        if not rule:
                            await conn.rollback()
                            return executed_count, all_alerts

                        r_uid = rule["user_id"]
                        wallet_id = None
                        if rule.get("wallet_id"):
                            await cur.execute(
                                """
                                SELECT wallet_id FROM wallets
                                WHERE wallet_id = %s AND user_id = %s AND status = 'ACTIVE'
                                FOR UPDATE
                                """,
                                (rule["wallet_id"], r_uid),
                            )
                            picked_w = await cur.fetchone()
                            if picked_w:
                                wallet_id = picked_w["wallet_id"]

                        if not wallet_id:
                            await cur.execute(
                                """
                                SELECT wallet_id FROM wallets
                                WHERE user_id = %s AND status = 'ACTIVE'
                                ORDER BY is_default DESC, wallet_id ASC
                                LIMIT 1
                                FOR UPDATE
                                """,
                                (r_uid,),
                            )
                            def_w = await cur.fetchone()
                            wallet_id = def_w["wallet_id"] if def_w else None

                        tx_id = str(uuid.uuid4())
                        amount = Decimal(str(rule["amount"]))
                        trans_type = rule["type"]
                        cat_id = rule.get("category_id")
                        trans_date = datetime.datetime.now()
                        note = f"[Tự động] {rule.get('note', '')}".strip()

                        await cur.execute(
                            """
                            INSERT INTO transactions (
                                transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                                amount, type, transaction_date, note, is_recurring, recurring_id, source
                            ) VALUES (%s, %s, %s, %s, NULL, %s, %s, %s, %s, TRUE, %s, 'RECURRING')
                            """,
                            (tx_id, r_uid, cat_id, wallet_id, amount, trans_type, trans_date, note, rule["recurring_id"]),
                        )

                        await FinanceRepository._apply_wallet_delta(
                            cur, r_uid, trans_type, amount, wallet_id, None, revert=False
                        )

                        if trans_type == "EXPENSE" and cat_id:
                            alerts = await FinanceRepository._check_and_update_budgets_atomic(
                                conn, r_uid, cat_id, trans_date, hierarchy=hierarchy
                            )
                            all_alerts.extend(alerts)

                        new_next = FinanceRepository._calc_next_run_date(rule["next_run_date"], rule["frequency"])
                        await cur.execute(
                            "UPDATE recurring_rules SET next_run_date = %s WHERE recurring_id = %s",
                            (new_next, rule["recurring_id"]),
                        )

                    await conn.commit()
                    executed_count += 1
                except Exception as e:
                    await conn.rollback()
                    raise e

    # --- WALLETS & ACCOUNTS ---
    @staticmethod
    async def list_wallets(user_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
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
        is_default = payload.get("is_default", False)
        bank_brand = payload.get("bank_brand") if wallet_type == "BANK" else None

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
                            initial_balance, currency, icon, color, is_default, bank_brand, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'ACTIVE')
                        """,
                        (wallet_id, user_id, name, wallet_type, initial_balance, initial_balance, currency, icon, color, is_default, bank_brand),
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
        if "is_default" in payload and payload["is_default"] is not None:
            updates.append("is_default = %s")
            params.append(payload["is_default"])
        if "bank_brand" in payload:
            updates.append("bank_brand = %s")
            params.append(payload["bank_brand"])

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
                async with conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE wallets SET status = 'ARCHIVED' WHERE wallet_id = %s AND user_id = %s",
                        (wallet_id, user_id),
                    )
                await conn.commit()
                return True
            except Exception as e:
                await conn.rollback()
                raise e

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
            existing = await FinanceRepository._get_by_idempotency_key(user_id, idempotency_key)
            if existing:
                return existing

        transaction_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # Global lock order 1: lock both wallets in canonical ascending wallet_id order
                    locked = await FinanceRepository._lock_wallets_ordered(
                        cur,
                        user_id,
                        [from_wallet_id, to_wallet_id],
                        require_active_ids={from_wallet_id, to_wallet_id},
                    )
                    from_w = locked[from_wallet_id]
                    to_w = locked[to_wallet_id]

                    if idempotency_key:
                        await cur.execute(
                            "SELECT * FROM transactions WHERE user_id = %s AND idempotency_key = %s",
                            (user_id, idempotency_key),
                        )
                        existing_tx = await cur.fetchone()
                        if existing_tx:
                            await conn.rollback()
                            return existing_tx

                    # Deduct from from_wallet, add to to_wallet
                    await FinanceRepository._apply_wallet_delta(
                        cur, user_id, "TRANSFER", Decimal(str(amount)), from_wallet_id, to_wallet_id, revert=False
                    )

                    # Insert transfer transaction record
                    transfer_note = note or f"Chuyển tiền: {from_w['name']} -> {to_w['name']}"
                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            amount, type, transaction_date, note, status, idempotency_key
                        ) VALUES (%s, %s, NULL, %s, %s, %s, 'TRANSFER', %s, %s, 'COMPLETED', %s)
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
                await conn.commit()
            except pymysql.err.IntegrityError as ie:
                await conn.rollback()
                if ie.args and ie.args[0] == 1062 and idempotency_key:
                    existing_tx = await FinanceRepository._get_by_idempotency_key(user_id, idempotency_key)
                    if existing_tx:
                        return existing_tx
                raise ie
            except Exception as e:
                await conn.rollback()
                raise e
        return await FinanceRepository.get_transaction(transaction_id, user_id)

    # --- BANK HUB INTEGRATION HELPERS ---
    @staticmethod
    async def link_bank_wallet_atomic(payload: dict) -> Dict[str, Any]:
        user_id = payload["user_id"]
        external_account_id = payload["external_account_id"]
        bank_brand = payload["bank_brand"]
        account_masked = payload["account_number_masked"]
        target_wallet_id = payload.get("wallet_id")
        initial_balance = Decimal(str(payload.get("initial_balance", 0)))
        now = datetime.datetime.now()

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT * FROM wallets
                        WHERE sync_provider = 'SEPAY_BANKHUB' AND external_account_id = %s
                        FOR UPDATE
                        """,
                        (external_account_id,),
                    )
                    existing = await cur.fetchone()
                    if existing:
                        if existing["user_id"] != user_id:
                            raise AppError("BANK_ACCOUNT_IN_USE", "Tài khoản ngân hàng này đã được liên kết với người dùng khác", status_code=409)
                        await cur.execute(
                            """
                            UPDATE wallets
                            SET status = 'ACTIVE', sync_status = 'CONNECTED',
                                bank_brand = %s, account_number_masked = %s, last_synced_at = %s
                            WHERE wallet_id = %s
                            """,
                            (bank_brand, account_masked, now, existing["wallet_id"]),
                        )
                        wallet_id = existing["wallet_id"]
                    elif target_wallet_id:
                        await cur.execute(
                            "SELECT * FROM wallets WHERE wallet_id = %s AND user_id = %s FOR UPDATE",
                            (target_wallet_id, user_id),
                        )
                        target = await cur.fetchone()
                        if not target:
                            raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví mục tiêu để liên kết", status_code=404)
                        await cur.execute(
                            """
                            UPDATE wallets
                            SET wallet_type = 'BANK', status = 'ACTIVE',
                                sync_provider = 'SEPAY_BANKHUB', external_account_id = %s,
                                bank_brand = %s, account_number_masked = %s,
                                sync_status = 'CONNECTED', last_synced_at = %s
                            WHERE wallet_id = %s AND user_id = %s
                            """,
                            (external_account_id, bank_brand, account_masked, now, target_wallet_id, user_id),
                        )
                        wallet_id = target_wallet_id
                    else:
                        wallet_id = str(uuid.uuid4())
                        wallet_name = f"{bank_brand} ({account_masked})"
                        await cur.execute(
                            """
                            INSERT INTO wallets (
                                wallet_id, user_id, name, wallet_type, balance, initial_balance,
                                currency, icon, color, is_default, status,
                                sync_provider, external_account_id, bank_brand, account_number_masked,
                                sync_status, last_synced_at
                            ) VALUES (%s, %s, %s, 'BANK', %s, %s, 'VND', 'Building2', '#3B82F6', FALSE, 'ACTIVE',
                                      'SEPAY_BANKHUB', %s, %s, %s, 'CONNECTED', %s)
                            """,
                            (
                                wallet_id, user_id, wallet_name, initial_balance, initial_balance,
                                external_account_id, bank_brand, account_masked, now,
                            ),
                        )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

        return await FinanceRepository.get_wallet(wallet_id, user_id)

    @staticmethod
    async def update_bank_wallet_status(
        user_id: str, external_account_id: str, sync_status: str, last_synced_at: Optional[datetime.datetime] = None
    ) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        SELECT wallet_id FROM wallets
                        WHERE user_id = %s AND sync_provider = 'SEPAY_BANKHUB' AND external_account_id = %s
                        """,
                        (user_id, external_account_id),
                    )
                    w = await cur.fetchone()
                    if not w:
                        await conn.rollback()
                        return None
                    if last_synced_at:
                        await cur.execute(
                            "UPDATE wallets SET sync_status = %s, last_synced_at = %s WHERE wallet_id = %s",
                            (sync_status, last_synced_at, w["wallet_id"]),
                        )
                    else:
                        await cur.execute(
                            "UPDATE wallets SET sync_status = %s WHERE wallet_id = %s",
                            (sync_status, w["wallet_id"]),
                        )
                await conn.commit()
                return await FinanceRepository.get_wallet(w["wallet_id"], user_id)
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def sync_bank_transaction_atomic(payload: dict) -> Tuple[Dict[str, Any], List[Dict[str, Any]], bool]:
        user_id = payload["user_id"]
        external_account_id = payload["external_account_id"]
        external_tx_id = payload["external_tx_id"]
        amount = Decimal(str(payload["amount"]))
        trans_type = payload["type"]
        trans_date = payload["transaction_date"]
        category_id = payload.get("category_id")
        note = payload.get("note", "")
        raw_data = payload.get("raw_data")
        raw_json = json.dumps(raw_data, ensure_ascii=False, default=str) if raw_data is not None else None
        now = datetime.datetime.now()
        alerts_to_trigger: List[Dict[str, Any]] = []

        # Fast non-locking pre-check & category hierarchy load outside DB transaction
        existing_pre = await FinanceRepository._get_by_external_tx(user_id, external_tx_id)
        if existing_pre:
            return existing_pre, [], False

        hierarchy = (
            await FinanceRepository.fetch_category_hierarchy()
            if trans_type == "EXPENSE" and category_id
            else ({}, {})
        )

        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    # Global lock order 1: lock mapped wallet row FIRST (avoids gap lock deadlock)
                    await cur.execute(
                        """
                        SELECT * FROM wallets
                        WHERE user_id = %s AND sync_provider = 'SEPAY_BANKHUB' AND external_account_id = %s
                        ORDER BY wallet_id ASC
                        FOR UPDATE
                        """,
                        (user_id, external_account_id),
                    )
                    wallet = await cur.fetchone()
                    if not wallet:
                        raise AppError("WALLET_NOT_FOUND", "Không tìm thấy ví ngân hàng tương ứng để đồng bộ giao dịch", status_code=404)

                    # Global lock order 2: idempotency check after acquiring parent wallet lock
                    await cur.execute(
                        """
                        SELECT * FROM transactions
                        WHERE user_id = %s AND source = 'SEPAY_BANKHUB' AND external_tx_id = %s
                        FOR UPDATE
                        """,
                        (user_id, external_tx_id),
                    )
                    existing_tx = await cur.fetchone()
                    if existing_tx:
                        await conn.rollback()
                        return existing_tx, [], False

                    wallet_id = wallet["wallet_id"]
                    transaction_id = str(uuid.uuid4())

                    await cur.execute(
                        """
                        INSERT INTO transactions (
                            transaction_id, user_id, category_id, wallet_id, to_wallet_id,
                            attachment_id, amount, type, transaction_date, note, is_recurring, recurring_id,
                            source, external_tx_id, external_raw_data
                        ) VALUES (%s, %s, %s, %s, NULL, NULL, %s, %s, %s, %s, FALSE, NULL, 'SEPAY_BANKHUB', %s, %s)
                        """,
                        (
                            transaction_id,
                            user_id,
                            category_id,
                            wallet_id,
                            amount,
                            trans_type,
                            trans_date,
                            note,
                            external_tx_id,
                            raw_json,
                        ),
                    )

                    await FinanceRepository._apply_wallet_delta(
                        cur, user_id, trans_type, amount, wallet_id, None, revert=False
                    )
                    await cur.execute(
                        "UPDATE wallets SET last_synced_at = %s WHERE wallet_id = %s",
                        (now, wallet_id),
                    )

                    if trans_type == "EXPENSE" and category_id:
                        alerts_to_trigger = await FinanceRepository._check_and_update_budgets_atomic(
                            conn, user_id, category_id, trans_date, hierarchy=hierarchy
                        )

                await conn.commit()
            except pymysql.err.IntegrityError as ie:
                await conn.rollback()
                if ie.args and ie.args[0] == 1062:
                    existing_tx = await FinanceRepository._get_by_external_tx(user_id, external_tx_id)
                    if existing_tx:
                        return existing_tx, [], False
                raise ie
            except Exception as e:
                await conn.rollback()
                raise e

        created = await FinanceRepository.get_transaction(transaction_id, user_id)
        return created, alerts_to_trigger, True
