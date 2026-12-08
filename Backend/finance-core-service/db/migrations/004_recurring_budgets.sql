-- Migrate fixed-range budgets to recurring budget templates with period snapshots (budget_cycles)
-- and per-period alert markers (budget_alerts.period_start).
USE finance_db;

SET @col_is_active := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND COLUMN_NAME = 'is_active'
);
SET @col_active_scope := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND COLUMN_NAME = 'active_scope'
);
SET @idx_active_scope := (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budgets'
      AND INDEX_NAME = 'uq_budget_active_scope'
);
SET @needs_budget_migration := (@col_is_active = 0 OR @col_active_scope = 0 OR @idx_active_scope = 0);

SET @ddl := IF(
    @col_is_active = 0,
    'ALTER TABLE budgets ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE AFTER period',
    'SELECT 1'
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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_budget_cycle_limit CHECK (amount_limit > 0),
    UNIQUE KEY uq_budget_cycle_period (budget_id, period, start_date),
    INDEX idx_budget_cycle_user (user_id, end_date, start_date),
    CONSTRAINT fk_budget_cycle_budget FOREIGN KEY (budget_id) REFERENCES budgets (budget_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO budget_cycles (
    cycle_id, budget_id, user_id, category_id, amount_limit, period, start_date, end_date,
    alert_threshold_80, alert_threshold_90, alert_threshold_100
)
SELECT
    UUID(),
    b.budget_id,
    b.user_id,
    b.category_id,
    b.amount_limit,
    b.period,
    b.start_date,
    b.end_date,
    EXISTS (SELECT 1 FROM budget_alerts ba WHERE ba.budget_id = b.budget_id AND ba.threshold_percent >= 80),
    EXISTS (SELECT 1 FROM budget_alerts ba WHERE ba.budget_id = b.budget_id AND ba.threshold_percent >= 90),
    EXISTS (SELECT 1 FROM budget_alerts ba WHERE ba.budget_id = b.budget_id AND ba.threshold_percent >= 100)
FROM budgets b;

-- Keep the latest fixed-range budget in each scope as the active recurring template.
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

-- Backfill historical monthly snapshots for active MONTH budgets across earlier months where the user has expenses.
INSERT IGNORE INTO budget_cycles (
    cycle_id, budget_id, user_id, category_id, amount_limit, period, start_date, end_date
)
SELECT
    UUID(),
    b.budget_id,
    b.user_id,
    b.category_id,
    b.amount_limit,
    'MONTH',
    tx_months.month_start,
    LAST_DAY(tx_months.month_start)
FROM budgets b
JOIN (
    SELECT DISTINCT
        user_id,
        STR_TO_DATE(DATE_FORMAT(transaction_date, '%Y-%m-01'), '%Y-%m-%d') AS month_start
    FROM transactions
    WHERE type = 'EXPENSE' AND status = 'COMPLETED'
) tx_months ON tx_months.user_id = b.user_id AND tx_months.month_start < b.start_date
WHERE b.is_active = TRUE AND b.period = 'MONTH' AND @needs_budget_migration;

SET @ddl := IF(
    @col_active_scope = 0,
    'ALTER TABLE budgets ADD COLUMN active_scope CHAR(36) GENERATED ALWAYS AS (CASE WHEN is_active THEN COALESCE(category_id, ''00000000-0000-0000-0000-000000000000'') ELSE NULL END) STORED AFTER end_date',
    'SELECT 1'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @ddl := IF(
    @idx_active_scope = 0,
    'ALTER TABLE budgets ADD UNIQUE KEY uq_budget_active_scope (user_id, period, active_scope)',
    'SELECT 1'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_period_start := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budget_alerts'
      AND COLUMN_NAME = 'period_start'
);
SET @ddl := IF(
    @col_period_start = 0,
    'ALTER TABLE budget_alerts ADD COLUMN period_start DATE NOT NULL DEFAULT ''2026-12-01'' AFTER budget_id',
    'SELECT 1'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

UPDATE budget_alerts ba
JOIN budgets b ON b.budget_id = ba.budget_id
SET ba.period_start = b.start_date
WHERE @col_period_start = 0;

SET @pk_cols := (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'budget_alerts'
      AND INDEX_NAME = 'PRIMARY'
);
SET @ddl := IF(
    @pk_cols < 3,
    'ALTER TABLE budget_alerts DROP PRIMARY KEY, ADD PRIMARY KEY (budget_id, period_start, threshold_percent)',
    'SELECT 1'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
