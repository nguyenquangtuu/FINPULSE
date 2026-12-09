SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;

CREATE DATABASE IF NOT EXISTS finance_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE finance_db;

CREATE TABLE IF NOT EXISTS wallets (
    wallet_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    name VARCHAR(100) NOT NULL,
    wallet_type ENUM('CASH', 'BANK', 'E_WALLET', 'SAVINGS', 'OTHER') NOT NULL DEFAULT 'CASH',
    balance DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    initial_balance DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    currency VARCHAR(10) NOT NULL DEFAULT 'VND',
    icon VARCHAR(50) NULL,
    color VARCHAR(20) NULL,
    account_number VARCHAR(32) NULL,
    linked_app_id VARCHAR(60) NULL,
    linked_connection_id CHAR(36) NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    status ENUM('ACTIVE', 'ARCHIVED') NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_wallet_name CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    UNIQUE KEY uq_wallet_linked_conn (linked_connection_id),
    INDEX idx_wallet_status (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS recurring_rules (
    recurring_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    wallet_id CHAR(36) NULL,
    category_id CHAR(36) NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    type ENUM('INCOME', 'EXPENSE') NOT NULL,
    note VARCHAR(255) NULL,
    frequency ENUM('DAILY', 'WEEKLY', 'MONTHLY') NOT NULL,
    anchor_day TINYINT UNSIGNED NULL,
    next_run_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_recurring_amount CHECK (amount > 0),
    INDEX idx_recurring_user (user_id),
    INDEX idx_recurring_due (is_active, next_run_date),
    CONSTRAINT fk_recurring_wallet FOREIGN KEY (wallet_id) REFERENCES wallets (wallet_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    category_id CHAR(36) NULL,
    wallet_id CHAR(36) NULL,
    to_wallet_id CHAR(36) NULL,
    attachment_id CHAR(36) NULL,
    amount DECIMAL(15, 2) NOT NULL,
    type ENUM('INCOME', 'EXPENSE', 'TRANSFER') NOT NULL,
    transaction_date DATETIME NOT NULL,
    note TEXT NULL,
    recurring_id CHAR(36) NULL,
    idempotency_key VARCHAR(64) NULL,
    status ENUM('COMPLETED', 'CANCELLED') NOT NULL DEFAULT 'COMPLETED',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_transaction_amount CHECK (amount > 0),
    UNIQUE KEY uq_trans_user_idempotency (user_id, idempotency_key),
    INDEX idx_trans_date (user_id, transaction_date),
    INDEX idx_trans_category (user_id, category_id),
    INDEX idx_trans_wallet (user_id, wallet_id),
    INDEX idx_trans_to_wallet (user_id, to_wallet_id),
    INDEX idx_trans_type (user_id, type),
    CONSTRAINT fk_trans_wallet FOREIGN KEY (wallet_id) REFERENCES wallets (wallet_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_to_wallet FOREIGN KEY (to_wallet_id) REFERENCES wallets (wallet_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_recurring FOREIGN KEY (recurring_id) REFERENCES recurring_rules (recurring_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS budgets (
    budget_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    category_id CHAR(36) NULL,
    amount_limit DECIMAL(15, 2) NOT NULL,
    period ENUM('WEEK', 'MONTH', 'YEAR') NOT NULL DEFAULT 'MONTH',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    active_scope CHAR(36) GENERATED ALWAYS AS (
        CASE WHEN is_active THEN COALESCE(category_id, '00000000-0000-0000-0000-000000000000') ELSE NULL END
    ) STORED,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_budget_limit CHECK (amount_limit > 0),
    CONSTRAINT chk_budget_dates CHECK (end_date >= start_date),
    INDEX idx_budget_user (user_id),
    INDEX idx_budget_active (user_id, is_active),
    UNIQUE KEY uq_budget_active_scope (user_id, period, active_scope)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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

CREATE TABLE IF NOT EXISTS budget_alerts (
    budget_id CHAR(36) NOT NULL,
    period_start DATE NOT NULL DEFAULT '2026-12-01',
    threshold_percent TINYINT UNSIGNED NOT NULL,
    triggered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (budget_id, period_start, threshold_percent),
    CONSTRAINT chk_alert_threshold CHECK (threshold_percent > 0 AND threshold_percent <= 100),
    CONSTRAINT fk_alert_budget FOREIGN KEY (budget_id) REFERENCES budgets (budget_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
