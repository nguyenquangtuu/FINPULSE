from datetime import datetime, timezone
import aiomysql
from app.core.config import get_pool


def _format_dt(dt_val) -> str | None:
    if dt_val is None:
        return None
    if isinstance(dt_val, datetime):
        if dt_val.tzinfo is None:
            dt_val = dt_val.replace(tzinfo=timezone.utc)
        return dt_val.isoformat()
    return str(dt_val)


def _format_account(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "username": row["username"],
        "password_hash": row["password_hash"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "balance": float(row["balance"]),
        "created_at": _format_dt(row.get("created_at")),
    }


async def find_by_username(username: str) -> dict | None:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT id, username, password_hash, full_name, email, phone, balance, created_at "
                "FROM accounts WHERE username = %s OR email = %s LIMIT 1",
                (username, username),
            )
            row = await cur.fetchone()
            return _format_account(row) if row else None


async def find_by_id(account_id: str | int) -> dict | None:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                "SELECT id, username, password_hash, full_name, email, phone, balance, created_at "
                "FROM accounts WHERE id = %s",
                (account_id,),
            )
            row = await cur.fetchone()
            return _format_account(row) if row else None


async def list_account_transactions(account_id: str | int, limit: int = 50) -> list[dict]:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(
                """
                SELECT id, account_id, transaction_type, amount, balance_before, balance_after,
                       reference_id, description, created_at
                FROM account_transactions
                WHERE account_id = %s
                ORDER BY id DESC
                LIMIT %s
                """,
                (account_id, int(limit)),
            )
            rows = await cur.fetchall()
            out = []
            for r in rows:
                out.append(
                    {
                        "tx_id": f"TDTU-IB-{r['id']}",
                        "raw_id": int(r["id"]),
                        "account_id": str(r["account_id"]),
                        # DEDUCT = money out (EXPENSE), REFUND = money returned (INCOME)
                        "type": "EXPENSE" if r["transaction_type"] == "DEDUCT" else "INCOME",
                        "transaction_type": r["transaction_type"],
                        "amount": float(r["amount"]),
                        "balance_before": float(r["balance_before"]),
                        "balance_after": float(r["balance_after"]),
                        "reference_id": r["reference_id"],
                        "description": r.get("description") or f"Giao dịch học phí #{r['reference_id']}",
                        "occurred_at": _format_dt(r.get("created_at")),
                    }
                )
            return out


async def deduct_balance(account_id: str | int, amount: float, transaction_id: str = "") -> dict | None:
    if amount <= 0:
        return None
    pool = get_pool()
    async with pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT balance FROM accounts WHERE id = %s FOR UPDATE",
                    (account_id,),
                )
                acc_before = await cur.fetchone()
                if not acc_before:
                    await conn.rollback()
                    return None

                if transaction_id:
                    await cur.execute(
                        "SELECT balance_after FROM account_transactions "
                        "WHERE account_id = %s AND reference_id = %s AND transaction_type = 'DEDUCT'",
                        (account_id, transaction_id),
                    )
                    existing = await cur.fetchone()
                    if existing:
                        await conn.commit()
                        return {"balance": float(existing["balance_after"])}

                balance_before = float(acc_before["balance"])
                if balance_before < amount:
                    await conn.rollback()
                    return None

                await cur.execute(
                    "UPDATE accounts SET balance = balance - %s WHERE id = %s AND balance >= %s",
                    (amount, account_id, amount),
                )
                if cur.rowcount == 0:
                    await conn.rollback()
                    return None

                await cur.execute("SELECT balance FROM accounts WHERE id = %s", (account_id,))
                acc_after = await cur.fetchone()
                balance_after = float(acc_after["balance"])

                if transaction_id:
                    await cur.execute(
                        "INSERT INTO account_transactions "
                        "(account_id, transaction_type, amount, balance_before, balance_after, reference_id, description) "
                        "VALUES (%s, 'DEDUCT', %s, %s, %s, %s, %s)",
                        (
                            account_id,
                            amount,
                            balance_before,
                            balance_after,
                            transaction_id,
                            f"Thanh toan hoc phi #{transaction_id}",
                        ),
                    )

                await conn.commit()
                return {"balance": balance_after}
        except Exception:
            await conn.rollback()
            raise


async def refund_balance(account_id: str | int, amount: float, transaction_id: str = "") -> dict | None:
    if amount <= 0:
        return None
    pool = get_pool()
    async with pool.acquire() as conn:
        await conn.begin()
        try:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT balance FROM accounts WHERE id = %s FOR UPDATE",
                    (account_id,),
                )
                acc_before = await cur.fetchone()
                if not acc_before:
                    await conn.rollback()
                    return None

                if transaction_id:
                    await cur.execute(
                        "SELECT balance_after FROM account_transactions "
                        "WHERE account_id = %s AND reference_id = %s AND transaction_type = 'REFUND'",
                        (account_id, transaction_id),
                    )
                    existing = await cur.fetchone()
                    if existing:
                        await conn.commit()
                        return {"balance": float(existing["balance_after"])}

                    if transaction_id.isdigit():
                        await cur.execute(
                            "SELECT id, amount FROM account_transactions "
                            "WHERE account_id = %s AND reference_id = %s AND transaction_type = 'DEDUCT'",
                            (account_id, transaction_id),
                        )
                        deduct_record = await cur.fetchone()
                        if not deduct_record or abs(float(deduct_record["amount"]) - float(amount)) > 0.01:
                            await conn.rollback()
                            return None

                balance_before = float(acc_before["balance"])

                await cur.execute(
                    "UPDATE accounts SET balance = balance + %s WHERE id = %s",
                    (amount, account_id),
                )
                if cur.rowcount == 0:
                    await conn.rollback()
                    return None

                await cur.execute("SELECT balance FROM accounts WHERE id = %s", (account_id,))
                acc_after = await cur.fetchone()
                balance_after = float(acc_after["balance"])

                if transaction_id:
                    await cur.execute(
                        "INSERT INTO account_transactions "
                        "(account_id, transaction_type, amount, balance_before, balance_after, reference_id, description) "
                        "VALUES (%s, 'REFUND', %s, %s, %s, %s, %s)",
                        (
                            account_id,
                            amount,
                            balance_before,
                            balance_after,
                            transaction_id,
                            f"Hoan tien Saga #{transaction_id}",
                        ),
                    )

                await conn.commit()
                return {"balance": balance_after}
        except Exception:
            await conn.rollback()
            raise
