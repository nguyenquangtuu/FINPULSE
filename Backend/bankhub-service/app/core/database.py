import aiomysql
import logging
from app.core.config import settings

logger = logging.getLogger("bankhub-service.db")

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


async def _ensure_database_and_tables():
    """Ensure bankhub_db and its tables exist even on pre-existing MySQL volumes."""
    conn = await aiomysql.connect(
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        user=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
        charset="utf8mb4",
    )
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{settings.MYSQL_DATABASE}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            await cur.execute(f"USE `{settings.MYSQL_DATABASE}`")
            await cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sepay_companies (
                    id CHAR(36) PRIMARY KEY,
                    user_id CHAR(36) NOT NULL UNIQUE,
                    company_xid VARCHAR(100) NOT NULL UNIQUE,
                    full_name VARCHAR(255) NOT NULL,
                    status VARCHAR(30) NOT NULL DEFAULT 'Active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_company_user (user_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            await cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sepay_link_sessions (
                    session_id CHAR(36) PRIMARY KEY,
                    user_id CHAR(36) NOT NULL,
                    company_xid VARCHAR(100) NOT NULL,
                    purpose ENUM('LINK_BANK_ACCOUNT', 'UNLINK_BANK_ACCOUNT', 'REACTIVATE_BANK_ACCOUNT') NOT NULL DEFAULT 'LINK_BANK_ACCOUNT',
                    target_wallet_id CHAR(36) NULL,
                    target_bank_account_xid VARCHAR(100) NULL,
                    link_token VARCHAR(255) NULL,
                    hosted_link_url TEXT NULL,
                    redirect_uri TEXT NULL,
                    status ENUM('PENDING', 'COMPLETED', 'FAILED', 'EXPIRED') NOT NULL DEFAULT 'PENDING',
                    expires_at DATETIME NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_session_user (user_id, status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            await cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sepay_bank_connections (
                    connection_id CHAR(36) PRIMARY KEY,
                    user_id CHAR(36) NOT NULL,
                    company_xid VARCHAR(100) NOT NULL,
                    bank_account_xid VARCHAR(100) NOT NULL UNIQUE,
                    wallet_id CHAR(36) NULL,
                    bank_brand VARCHAR(100) NOT NULL,
                    account_number VARCHAR(50) NOT NULL,
                    account_number_masked VARCHAR(50) NOT NULL,
                    account_holder_name VARCHAR(150) NULL,
                    status ENUM('CONNECTED', 'INACTIVE', 'UNLINKED') NOT NULL DEFAULT 'CONNECTED',
                    last_tx_cursor DATETIME NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_conn_user (user_id, status),
                    INDEX idx_conn_acc_num (account_number)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            await cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sepay_webhook_logs (
                    log_id CHAR(36) PRIMARY KEY,
                    event_xid VARCHAR(100) NULL,
                    event_type VARCHAR(80) NOT NULL,
                    payload JSON NOT NULL,
                    process_status ENUM('RECEIVED', 'PROCESSED', 'IGNORED', 'FAILED') NOT NULL DEFAULT 'RECEIVED',
                    error_message TEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_webhook_type (event_type, created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
        await conn.commit()
    finally:
        conn.close()


async def connect_db():
    global _actual_pool
    try:
        await _ensure_database_and_tables()
        _actual_pool = await aiomysql.create_pool(
            host=settings.MYSQL_HOST,
            port=settings.MYSQL_PORT,
            user=settings.MYSQL_USER,
            password=settings.MYSQL_PASSWORD,
            db=settings.MYSQL_DATABASE,
            charset="utf8mb4",
            init_command="SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci",
            autocommit=True,
            minsize=1,
            maxsize=15,
        )
        logger.info("Connected to MySQL bankhub_db pool successfully")
    except Exception as e:
        logger.error(f"Failed to connect to MySQL bankhub_db: {e}")
        raise e


async def close_db():
    global _actual_pool
    if _actual_pool:
        _actual_pool.close()
        await _actual_pool.wait_closed()
        logger.info("Closed MySQL bankhub_db pool")
