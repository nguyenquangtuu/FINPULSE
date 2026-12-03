-- Migrate fixed-range budgets to recurring budget templates with period snapshots.
-- Existing date ranges and alert flags are preserved in budget_cycles.
-- Run against finance_db after deployment.
USE finance_db;

SET @column_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND COLUMN_NAME = 'is_active'
);
SET @active_scope_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND COLUMN_NAME = 'active_scope'
);
SET @active_scope_index_exists := (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND INDEX_NAME = 'uq_budget_active_scope'
);
SET @needs_budget_migration :=
    @column_exists = 0 OR @active_scope_exists = 0 OR @active_scope_index_exists = 0;
SET @ddl := IF(
    @column_exists = 0,
    'ALTER TABLE budgets ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE AFTER period',
    'SELECT ''budgets.is_active already exists'' AS note'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS budget_cycles (
    cycle_id CHAR(36) PRIMARY KEY,
    budget_id CHAR(36) NOT NULL,
    user_id CHAR(36) NOT NULL,
    category_id CHAR(36) NULL,
    amount_limit DECIMAL(15, 2) NOT NULL,
    period ENUM('WEEK', 'MONTH', 'YEAR') NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    alert_threshold_80 BOOLEAN NOT NULL DEFAULT FALSE,
    alert_threshold_90 BOOLEAN NOT NULL DEFAULT FALSE,
    alert_threshold_100 BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_budget_cycle_limit CHECK (amount_limit > 0),
    UNIQUE KEY uq_budget_cycle_period (budget_id, period, start_date),
    INDEX idx_budget_cycle_user (user_id, end_date, start_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO budget_cycles (
    cycle_id, budget_id, user_id, category_id, amount_limit, period, start_date, end_date,
    alert_threshold_80, alert_threshold_90, alert_threshold_100
)
SELECT
    UUID(), budget_id, user_id, category_id, amount_limit, period, start_date, end_date,
    alert_threshold_80, alert_threshold_90, alert_threshold_100
FROM budgets;

-- Keep the latest fixed-range budget in each scope as the recurring template.
UPDATE budgets SET is_active = FALSE WHERE @needs_budget_migration;
UPDATE budgets b
JOIN (
    SELECT budget_id
    FROM (
        SELECT
            budget_id,
            ROW_NUMBER() OVER (
                PARTITION BY user_id, COALESCE(category_id, ''), period
                ORDER BY start_date DESC, created_at DESC, budget_id DESC
            ) AS row_num
        FROM budgets
    ) ranked
    WHERE row_num = 1
) latest ON latest.budget_id = b.budget_id
SET b.is_active = TRUE
WHERE @needs_budget_migration;

SET @column_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND COLUMN_NAME = 'active_scope'
);
SET @ddl := IF(
    @column_exists = 0,
    'ALTER TABLE budgets ADD COLUMN active_scope CHAR(36) GENERATED ALWAYS AS (CASE WHEN is_active THEN COALESCE(category_id, ''00000000-0000-0000-0000-000000000000'') ELSE NULL END) STORED',
    'SELECT ''budgets.active_scope already exists'' AS note'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @index_exists := (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND INDEX_NAME = 'uq_budget_active_scope'
);
SET @ddl := IF(
    @index_exists = 0,
    'ALTER TABLE budgets ADD UNIQUE KEY uq_budget_active_scope (user_id, period, active_scope)',
    'SELECT ''uq_budget_active_scope already exists'' AS note'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
