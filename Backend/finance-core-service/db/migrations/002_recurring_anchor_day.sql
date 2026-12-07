-- Idempotent migration: add anchor_day to recurring_rules to preserve end-of-month schedules (29/30/31)
USE finance_db;

SET @col_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'recurring_rules'
      AND COLUMN_NAME = 'anchor_day'
);

SET @ddl := IF(
    @col_exists = 0,
    'ALTER TABLE recurring_rules ADD COLUMN anchor_day TINYINT UNSIGNED NULL AFTER frequency',
    'SELECT ''recurring_rules.anchor_day already exists'' AS note'
);

PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
