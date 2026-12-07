USE finance_db;

SET @col_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'transactions'
      AND COLUMN_NAME = 'idempotency_key'
);
SET @add_col_sql := IF(
    @col_exists = 0,
    'ALTER TABLE transactions ADD COLUMN idempotency_key VARCHAR(64) NULL AFTER recurring_id',
    'SELECT 1'
);
PREPARE stmt_col FROM @add_col_sql;
EXECUTE stmt_col;
DEALLOCATE PREPARE stmt_col;

SET @idx_exists := (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'transactions'
      AND INDEX_NAME = 'uq_trans_user_idempotency'
);
SET @add_idx_sql := IF(
    @idx_exists = 0,
    'ALTER TABLE transactions ADD UNIQUE KEY uq_trans_user_idempotency (user_id, idempotency_key)',
    'SELECT 1'
);
PREPARE stmt_idx FROM @add_idx_sql;
EXECUTE stmt_idx;
DEALLOCATE PREPARE stmt_idx;
