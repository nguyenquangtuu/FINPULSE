import aiomysql
import logging
from app.core.config import settings

logger = logging.getLogger("finance-core-service.db")

_actual_pool: aiomysql.Pool | None = None

class DBPoolProxy:
    def acquire(self, *args, **kwargs):
        if _actual_pool is None:
            raise RuntimeError("Database pool has not been initialized yet")
        return _actual_pool.acquire(*args, **kwargs)

    def close(self):
        if _actual_pool:
            _actual_pool.close()

    async def wait_closed(self):
        if _actual_pool:
            await _actual_pool.wait_closed()

db_pool = DBPoolProxy()

async def connect_db():
    global _actual_pool
    try:
        _actual_pool = await aiomysql.create_pool(
            host=settings.MYSQL_HOST,
            port=settings.MYSQL_PORT,
            user=settings.MYSQL_USER,
            password=settings.MYSQL_PASSWORD,
            db=settings.MYSQL_DATABASE,
            charset="utf8mb4",
            init_command="SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci",
            autocommit=True, # Read queries see fresh snapshots; write methods use explicit conn.begin()
            minsize=1,
            maxsize=15,
        )
        logger.info("Connected to MySQL finance_db pool successfully")
        await ensure_schema_migrations()
    except Exception as e:
        logger.error(f"Failed to connect to MySQL finance_db: {e}")
        raise e

async def ensure_schema_migrations():
    """Apply idempotent schema migrations for existing MySQL volumes."""
    wallet_columns = [
        ("sync_provider", "ENUM('MANUAL', 'SEPAY_BANKHUB') NOT NULL DEFAULT 'MANUAL'"),
        ("external_account_id", "VARCHAR(100) NULL"),
        ("bank_brand", "VARCHAR(100) NULL"),
        ("account_number_masked", "VARCHAR(50) NULL"),
        ("sync_status", "ENUM('NONE', 'CONNECTED', 'INACTIVE', 'UNLINKED') NOT NULL DEFAULT 'NONE'"),
        ("last_synced_at", "DATETIME NULL"),
    ]
    trans_columns = [
        ("source", "ENUM('MANUAL', 'RECURRING', 'OCR', 'SEPAY_BANKHUB') NOT NULL DEFAULT 'MANUAL'"),
        ("external_tx_id", "VARCHAR(120) NULL"),
        ("external_raw_data", "JSON NULL"),
        ("idempotency_key", "VARCHAR(100) NULL"),
    ]
    recurring_columns = [
        ("wallet_id", "CHAR(36) NULL"),
    ]

    async with _actual_pool.acquire() as conn:
        async with conn.cursor() as cur:
            for table, cols in [
                ("wallets", wallet_columns),
                ("transactions", trans_columns),
                ("recurring_rules", recurring_columns),
            ]:
                for col_name, col_def in cols:
                    await cur.execute(
                        """
                        SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
                        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
                        """,
                        (settings.MYSQL_DATABASE, table, col_name),
                    )
                    exists = (await cur.fetchone())[0]
                    if not exists:
                        await cur.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")

            for table, idx_name, idx_def in [
                ("wallets", "uq_wallet_external_account", "ADD UNIQUE KEY uq_wallet_external_account (sync_provider, external_account_id)"),
                ("transactions", "uq_trans_external", "ADD UNIQUE KEY uq_trans_external (user_id, source, external_tx_id)"),
                ("transactions", "uq_trans_idempotency", "ADD UNIQUE KEY uq_trans_idempotency (user_id, idempotency_key)"),
            ]:
                await cur.execute(
                    """
                    SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND INDEX_NAME = %s
                    """,
                    (settings.MYSQL_DATABASE, table, idx_name),
                )
                idx_exists = (await cur.fetchone())[0]
                if not idx_exists:
                    await cur.execute(f"ALTER TABLE {table} {idx_def}")
        await conn.commit()
    logger.info("Finance DB schema migrations verified")

async def close_db():
    global _actual_pool
    if _actual_pool:
        _actual_pool.close()
        await _actual_pool.wait_closed()
        logger.info("Closed MySQL finance_db pool")
