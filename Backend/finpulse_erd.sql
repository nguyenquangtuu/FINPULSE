-- FINPULSE consolidated database schema for ERD/import.
-- MySQL 8.0
-- Contains the current schema of all five database-per-service databases.
-- Seed/sample data is intentionally excluded.
--
-- Cross-service IDs (such as user_id, category_id, attachment_id, and
-- transaction_id) are logical references only. The services do not declare
-- cross-database foreign keys. The only declared foreign key is
-- categories.parent_id -> categories.category_id.
--
-- Logical cross-service references:
--   auth_db.users.user_id <- sessions.user_id
--   auth_db.users.user_id <- finance_db user_id columns
--   auth_db.users.user_id <- category_db user_id columns
--   auth_db.users.user_id <- attachment_db.attachments.user_id
--   auth_db.users.user_id <- notification_db user_id columns
--   category_db.categories.category_id <- finance_db category_id columns
--   finance_db.transactions.transaction_id <- attachment_db.attachments.transaction_id
--   attachment_db.attachments.attachment_id <- finance_db.transactions.attachment_id
--   finance_db.wallets.wallet_id <- finance_db.transactions.wallet_id/to_wallet_id
--   finance_db.recurring_rules.recurring_id <- finance_db.transactions.recurring_id
--   finance_db.budgets.budget_id <- finance_db.budget_cycles.budget_id

SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;

CREATE DATABASE IF NOT EXISTS auth_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS finance_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS category_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS attachment_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS notification_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE auth_db;

CREATE TABLE IF NOT EXISTS users (
    user_id CHAR(36) PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    status ENUM('ACTIVE', 'INACTIVE', 'LOCKED') NOT NULL DEFAULT 'ACTIVE',
    role ENUM('USER', 'ADMIN') NOT NULL DEFAULT 'USER',
    currency ENUM('VND', 'USD') NOT NULL DEFAULT 'VND',
    avatar_url VARCHAR(500) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_email (email),
    INDEX idx_user_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sessions (
    session_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    refresh_token TEXT NOT NULL,
    device_info VARCHAR(255) NULL,
    ip_address VARCHAR(50) NULL,
    status ENUM('ACTIVE', 'REVOKED') NOT NULL DEFAULT 'ACTIVE',
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_session_user (user_id),
    INDEX idx_session_status (status),
    CONSTRAINT fk_session_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS email_otps (
    otp_id CHAR(36) PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    otp_code VARCHAR(6) NOT NULL,
    otp_type ENUM('REGISTER', 'LOGIN') NOT NULL,
    full_name VARCHAR(150) NULL,
    attempts INT NOT NULL DEFAULT 0,
    is_used BOOLEAN NOT NULL DEFAULT FALSE,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_otp_email (email),
    INDEX idx_otp_active (email, is_used, expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    status ENUM('ACTIVE', 'ARCHIVED') NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_wallet_user (user_id),
    INDEX idx_wallet_status (user_id, status),
    CONSTRAINT fk_wallet_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS recurring_rules (
    recurring_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    category_id CHAR(36) NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    type ENUM('INCOME', 'EXPENSE') NOT NULL,
    note VARCHAR(255) NULL,
    frequency ENUM('DAILY', 'WEEKLY', 'MONTHLY') NOT NULL,
    next_run_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_recurring_user (user_id),
    INDEX idx_recurring_due (is_active, next_run_date),
    CONSTRAINT fk_recurring_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_recurring_category FOREIGN KEY (category_id)
        REFERENCES category_db.categories (category_id) ON DELETE RESTRICT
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
    is_recurring BOOLEAN NOT NULL DEFAULT FALSE,
    recurring_id CHAR(36) NULL,
    status ENUM('COMPLETED', 'CANCELLED') NOT NULL DEFAULT 'COMPLETED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_transaction_amount CHECK (amount > 0),
    INDEX idx_trans_user (user_id),
    INDEX idx_trans_date (user_id, transaction_date),
    INDEX idx_trans_category (user_id, category_id),
    INDEX idx_trans_wallet (user_id, wallet_id),
    INDEX idx_trans_type (user_id, type),
    CONSTRAINT fk_trans_wallet FOREIGN KEY (wallet_id)
        REFERENCES wallets (wallet_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_to_wallet FOREIGN KEY (to_wallet_id)
        REFERENCES wallets (wallet_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_recurring FOREIGN KEY (recurring_id)
        REFERENCES recurring_rules (recurring_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_trans_category FOREIGN KEY (category_id)
        REFERENCES category_db.categories (category_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS transaction_idempotency (
    user_id CHAR(36) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    transaction_id CHAR(36) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, idempotency_key),
    UNIQUE KEY uq_idempotency_transaction (transaction_id),
    CONSTRAINT fk_idempotency_transaction FOREIGN KEY (transaction_id)
        REFERENCES transactions (transaction_id) ON DELETE CASCADE,
    CONSTRAINT fk_idempotency_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE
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
    alert_threshold_80 BOOLEAN NOT NULL DEFAULT FALSE,
    alert_threshold_90 BOOLEAN NOT NULL DEFAULT FALSE,
    alert_threshold_100 BOOLEAN NOT NULL DEFAULT FALSE,
    active_scope CHAR(36) GENERATED ALWAYS AS (
        CASE WHEN is_active THEN COALESCE(category_id, '00000000-0000-0000-0000-000000000000') ELSE NULL END
    ) STORED,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_budget_limit CHECK (amount_limit > 0),
    INDEX idx_budget_user (user_id),
    INDEX idx_budget_active (user_id, is_active),
    UNIQUE KEY uq_budget_active_scope (user_id, period, active_scope),
    CONSTRAINT fk_budget_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_budget_category FOREIGN KEY (category_id)
        REFERENCES category_db.categories (category_id) ON DELETE SET NULL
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
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_budget_cycle_limit CHECK (amount_limit > 0),
    UNIQUE KEY uq_budget_cycle_period (budget_id, period, start_date),
    INDEX idx_budget_cycle_user (user_id, end_date, start_date),
    CONSTRAINT fk_budget_cycle_budget FOREIGN KEY (budget_id)
        REFERENCES budgets (budget_id) ON DELETE CASCADE,
    CONSTRAINT fk_budget_cycle_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_budget_cycle_category FOREIGN KEY (category_id)
        REFERENCES category_db.categories (category_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

USE category_db;

CREATE TABLE IF NOT EXISTS categories (
    category_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NULL,
    name VARCHAR(100) NOT NULL,
    type ENUM('INCOME', 'EXPENSE') NOT NULL,
    icon VARCHAR(50) NOT NULL DEFAULT 'folder',
    color VARCHAR(20) NOT NULL DEFAULT '#3B82F6',
    parent_id CHAR(36) NULL,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_category_user (user_id),
    INDEX idx_category_parent (parent_id),
    INDEX idx_category_active (user_id, is_archived),
    CONSTRAINT fk_category_parent FOREIGN KEY (parent_id)
        REFERENCES categories (category_id) ON DELETE SET NULL,
    CONSTRAINT fk_category_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_category_overrides (
    user_id CHAR(36) NOT NULL,
    category_id CHAR(36) NOT NULL,
    name VARCHAR(100) NULL,
    icon VARCHAR(50) NULL,
    color VARCHAR(20) NULL,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, category_id),
    CONSTRAINT fk_override_category FOREIGN KEY (category_id)
        REFERENCES categories (category_id) ON DELETE CASCADE,
    CONSTRAINT fk_override_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

USE attachment_db;

CREATE TABLE IF NOT EXISTS attachments (
    attachment_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    transaction_id CHAR(36) NULL,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(100) NOT NULL,
    file_size INT NOT NULL,
    storage_key VARCHAR(500) NOT NULL,
    storage_provider VARCHAR(50) NOT NULL DEFAULT 'MINIO',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_attach_user (user_id),
    INDEX idx_attach_trans (transaction_id),
    CONSTRAINT fk_attach_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_attach_trans FOREIGN KEY (transaction_id)
        REFERENCES finance_db.transactions (transaction_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

USE notification_db;

CREATE TABLE IF NOT EXISTS notifications (
    notification_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    type ENUM('BUDGET_WARNING', 'REMINDER', 'SYSTEM') NOT NULL,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    data JSON NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    dedupe_key VARCHAR(120) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notif_user (user_id),
    INDEX idx_notif_unread (user_id, is_read),
    UNIQUE KEY uq_notifications_dedupe_key (dedupe_key),
    CONSTRAINT fk_notif_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id CHAR(36) PRIMARY KEY,
    email_alerts_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    daily_reminder_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    daily_reminder_time VARCHAR(10) NOT NULL DEFAULT '20:00',
    timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_notif_pref_user FOREIGN KEY (user_id)
        REFERENCES auth_db.users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
