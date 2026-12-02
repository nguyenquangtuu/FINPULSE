import uuid
import json
import datetime
from typing import Optional, List, Dict, Any
import aiomysql
from app.core.database import db_pool


class BankHubRepository:
    @staticmethod
    async def get_company_by_user(user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM sepay_companies WHERE user_id = %s", (user_id,))
                return await cur.fetchone()

    @staticmethod
    async def upsert_company(user_id: str, company_xid: str, full_name: str, status: str = "Active") -> Dict[str, Any]:
        rec_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        INSERT INTO sepay_companies (id, user_id, company_xid, full_name, status)
                        VALUES (%s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            company_xid = VALUES(company_xid),
                            full_name = VALUES(full_name),
                            status = VALUES(status)
                        """,
                        (rec_id, user_id, company_xid, full_name, status),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await BankHubRepository.get_company_by_user(user_id)

    @staticmethod
    async def create_link_session(
        session_id: str,
        user_id: str,
        company_xid: str,
        purpose: str,
        target_wallet_id: Optional[str],
        target_bank_account_xid: Optional[str],
        link_token: Optional[str],
        hosted_link_url: Optional[str],
        redirect_uri: Optional[str],
        expires_at: Optional[datetime.datetime],
    ) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        INSERT INTO sepay_link_sessions (
                            session_id, user_id, company_xid, purpose,
                            target_wallet_id, target_bank_account_xid,
                            link_token, hosted_link_url, redirect_uri, status, expires_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'PENDING', %s)
                        """,
                        (
                            session_id, user_id, company_xid, purpose,
                            target_wallet_id, target_bank_account_xid,
                            link_token, hosted_link_url, redirect_uri, expires_at,
                        ),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await BankHubRepository.get_link_session(session_id)

    @staticmethod
    async def get_link_session(session_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM sepay_link_sessions WHERE session_id = %s", (session_id,))
                return await cur.fetchone()

    @staticmethod
    async def get_latest_pending_session(company_xid: str, purpose: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT * FROM sepay_link_sessions
                    WHERE company_xid = %s AND purpose = %s AND status = 'PENDING'
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (company_xid, purpose),
                )
                return await cur.fetchone()

    @staticmethod
    async def mark_session_completed(session_id: str):
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE sepay_link_sessions SET status = 'COMPLETED' WHERE session_id = %s",
                        (session_id,),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def get_user_by_company_xid(company_xid: str) -> Optional[str]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT user_id FROM sepay_companies WHERE company_xid = %s", (company_xid,))
                row = await cur.fetchone()
                return row["user_id"] if row else None

    @staticmethod
    async def upsert_connection(
        user_id: str,
        company_xid: str,
        bank_account_xid: str,
        wallet_id: Optional[str],
        bank_brand: str,
        account_number: str,
        account_number_masked: str,
        account_holder_name: Optional[str],
        status: str = "CONNECTED",
    ) -> Dict[str, Any]:
        conn_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT * FROM sepay_bank_connections WHERE bank_account_xid = %s",
                        (bank_account_xid,),
                    )
                    existing = await cur.fetchone()
                    if existing:
                        await cur.execute(
                            """
                            UPDATE sepay_bank_connections
                            SET wallet_id = COALESCE(%s, wallet_id),
                                bank_brand = %s,
                                account_number = %s,
                                account_number_masked = %s,
                                account_holder_name = COALESCE(%s, account_holder_name),
                                status = %s
                            WHERE bank_account_xid = %s
                            """,
                            (
                                wallet_id, bank_brand, account_number, account_number_masked,
                                account_holder_name, status, bank_account_xid,
                            ),
                        )
                        conn_id = existing["connection_id"]
                    else:
                        await cur.execute(
                            """
                            INSERT INTO sepay_bank_connections (
                                connection_id, user_id, company_xid, bank_account_xid, wallet_id,
                                bank_brand, account_number, account_number_masked, account_holder_name, status
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                conn_id, user_id, company_xid, bank_account_xid, wallet_id,
                                bank_brand, account_number, account_number_masked, account_holder_name, status,
                            ),
                        )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return await BankHubRepository.get_connection(conn_id, user_id)

    @staticmethod
    async def list_connections(user_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM sepay_bank_connections WHERE user_id = %s ORDER BY created_at DESC",
                    (user_id,),
                )
                return await cur.fetchall()

    @staticmethod
    async def list_all_active_connections() -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM sepay_bank_connections WHERE status = 'CONNECTED'")
                return await cur.fetchall()

    @staticmethod
    async def get_connection(connection_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM sepay_bank_connections WHERE connection_id = %s AND user_id = %s",
                    (connection_id, user_id),
                )
                return await cur.fetchone()

    @staticmethod
    async def find_connection_by_xid(bank_account_xid: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM sepay_bank_connections WHERE bank_account_xid = %s",
                    (bank_account_xid,),
                )
                return await cur.fetchone()

    @staticmethod
    async def find_connection_by_account_number(account_number: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT * FROM sepay_bank_connections WHERE account_number = %s AND status = 'CONNECTED' LIMIT 1",
                    (account_number,),
                )
                return await cur.fetchone()

    @staticmethod
    async def update_connection_status(bank_account_xid: str, status: str):
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE sepay_bank_connections SET status = %s WHERE bank_account_xid = %s",
                        (status, bank_account_xid),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def update_last_tx_cursor(connection_id: str, cursor_dt: datetime.datetime):
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        UPDATE sepay_bank_connections
                        SET last_tx_cursor = GREATEST(COALESCE(last_tx_cursor, '1970-01-01 00:00:00'), %s)
                        WHERE connection_id = %s
                        """,
                        (cursor_dt, connection_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def has_processed_webhook_event(event_xid: Optional[str]) -> bool:
        if not event_xid:
            return False
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT 1 FROM sepay_webhook_logs WHERE event_xid = %s AND process_status = 'PROCESSED' LIMIT 1",
                    (event_xid,),
                )
                return (await cur.fetchone()) is not None

    @staticmethod
    async def log_webhook(event_xid: Optional[str], event_type: str, payload: dict) -> str:
        log_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        INSERT INTO sepay_webhook_logs (log_id, event_xid, event_type, payload, process_status)
                        VALUES (%s, %s, %s, %s, 'RECEIVED')
                        """,
                        (log_id, event_xid, event_type, json.dumps(payload, ensure_ascii=False, default=str)),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
        return log_id

    @staticmethod
    async def update_webhook_log(log_id: str, status: str, error_message: Optional[str] = None):
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE sepay_webhook_logs SET process_status = %s, error_message = %s WHERE log_id = %s",
                        (status, error_message, log_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e
