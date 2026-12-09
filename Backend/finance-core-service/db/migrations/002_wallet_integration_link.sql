-- Idempotent addition of minimal 3NF cross-service foreign keys on wallets
USE finance_db;

SET @col_app := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db' AND TABLE_NAME = 'wallets' AND COLUMN_NAME = 'linked_app_id'
);
SET @sql_col_app := IF(
    @col_app = 0,
    'ALTER TABLE wallets ADD COLUMN linked_app_id VARCHAR(60) NULL AFTER account_number',
    'SELECT 1'
);
PREPARE s_col_app FROM @sql_col_app;
EXECUTE s_col_app;
DEALLOCATE PREPARE s_col_app;

SET @col_conn := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db' AND TABLE_NAME = 'wallets' AND COLUMN_NAME = 'linked_connection_id'
);
SET @sql_col_conn := IF(
    @col_conn = 0,
    'ALTER TABLE wallets ADD COLUMN linked_connection_id CHAR(36) NULL AFTER linked_app_id',
    'SELECT 1'
);
PREPARE s_col_conn FROM @sql_col_conn;
EXECUTE s_col_conn;
DEALLOCATE PREPARE s_col_conn;

SET @idx_conn := (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db' AND TABLE_NAME = 'wallets' AND INDEX_NAME = 'uq_wallet_linked_conn'
);
SET @sql_idx_conn := IF(
    @idx_conn = 0,
    'ALTER TABLE wallets ADD UNIQUE KEY uq_wallet_linked_conn (linked_connection_id)',
    'SELECT 1'
);
PREPARE s_idx_conn FROM @sql_idx_conn;
EXECUTE s_idx_conn;
DEALLOCATE PREPARE s_idx_conn;
