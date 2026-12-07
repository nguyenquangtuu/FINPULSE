import uuid
from typing import Optional, List, Dict, Any
import aiomysql
from app.core.database import db_pool

class AttachmentRepository:
    @staticmethod
    async def get_by_id(attachment_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT * FROM attachments WHERE attachment_id = %s", (attachment_id,))
                return await cur.fetchone()

    @staticmethod
    async def create(
        user_id: str,
        file_name: str,
        file_type: str,
        file_size: int,
        storage_key: str,
        transaction_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        attachment_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO attachments (attachment_id, user_id, transaction_id, file_name, file_type, file_size, storage_key, storage_provider)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'MINIO')
                    """,
                    (attachment_id, user_id, transaction_id, file_name, file_type, file_size, storage_key),
                )
        return await AttachmentRepository.get_by_id(attachment_id)

    @staticmethod
    async def link_transaction(attachment_id: str, transaction_id: str, user_id: Optional[str] = None) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                if user_id:
                    await cur.execute(
                        "UPDATE attachments SET transaction_id = %s WHERE attachment_id = %s AND user_id = %s",
                        (transaction_id, attachment_id, user_id),
                    )
                else:
                    await cur.execute(
                        "UPDATE attachments SET transaction_id = %s WHERE attachment_id = %s",
                        (transaction_id, attachment_id),
                    )
                return cur.rowcount > 0

    @staticmethod
    async def list_orphan_attachments(older_than_hours: int = 24, limit: int = 200) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT attachment_id, storage_key
                    FROM attachments
                    WHERE transaction_id IS NULL
                      AND created_at < DATE_SUB(NOW(), INTERVAL %s HOUR)
                    LIMIT %s
                    """,
                    (older_than_hours, limit),
                )
                return await cur.fetchall()

    @staticmethod
    async def delete(attachment_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM attachments WHERE attachment_id = %s", (attachment_id,))

    @staticmethod
    async def get_storage_stats() -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT
                        COUNT(*) AS total_files,
                        COALESCE(SUM(file_size), 0) AS total_bytes
                    FROM attachments
                    """
                )
                row = await cur.fetchone() or {}
                return {
                    "total_files": int(row.get("total_files", 0)),
                    "total_bytes": int(row.get("total_bytes", 0)),
                }

    @staticmethod
    async def list_by_user(user_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute("SELECT attachment_id, storage_key FROM attachments WHERE user_id = %s", (user_id,))
                return await cur.fetchall()

    @staticmethod
    async def delete_by_user(user_id: str) -> int:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM attachments WHERE user_id = %s", (user_id,))
                return cur.rowcount
