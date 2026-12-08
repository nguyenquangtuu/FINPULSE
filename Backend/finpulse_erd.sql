-- FINPULSE consolidated database schema (Database-per-Service reference & import).
-- MySQL 8.0 | Character set: utf8mb4_unicode_ci
-- Synchronized 1:1 with all 5 production microservice schemas (17 tables total):
--   1. auth_db         (5 tables): users, sessions, email_otps, system_settings, admin_audit_logs
--   2. finance_db      (6 tables): wallets, recurring_rules, transactions, budgets, budget_cycles, budget_alerts
--   3. category_db     (2 tables): categories, user_category_overrides
--   4. attachment_db   (1 table) : attachments
--   5. notification_db (3 tables): notifications, notification_preferences, system_broadcasts
--
-- Seed/sample data is intentionally excluded.
--
-- Microservices boundary rule:
--   * Physical FOREIGN KEY constraints are declared ONLY within the same service database
--     (11 intra-database FKs total).
--   * Cross-service identifiers (user_id, category_id, attachment_id, transaction_id, etc.)
--     are loose-coupled logical references enforced via REST APIs & distributed Saga workflows:
--       - auth_db.users.user_id              <- finance_db.{wallets, recurring_rules, transactions, budgets, budget_cycles}.user_id
--       - auth_db.users.user_id              <- category_db.{categories, user_category_overrides}.user_id
--       - auth_db.users.user_id              <- attachment_db.attachments.user_id
--       - auth_db.users.user_id              <- notification_db.{notifications, notification_preferences}.user_id
--       - auth_db.users.email                <- auth_db.email_otps.email, notification_db.system_broadcasts.sent_by_email
--       - category_db.categories.category_id <- finance_db.{recurring_rules, transactions, budgets, budget_cycles}.category_id
--       - finance_db.transactions.transaction_id <-> attachment_db.attachments.transaction_id / transactions.attachment_id
--       - notification_db.system_broadcasts.broadcast_id <- notification_db.notifications.data->'$.broadcast_id'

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

-- ============================================================================
-- 1. AUTH SERVICE DATABASE (auth_db — 5 tables)
-- ============================================================================
USE auth_db;

CREATE TABLE IF NOT EXISTS users (
    user_id CHAR(36) PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    status ENUM('ACTIVE', 'INACTIVE', 'LOCKED') NOT NULL DEFAULT 'ACTIVE',
    role ENUM('USER', 'ADMIN') NOT NULL DEFAULT 'USER',
    currency ENUM('VND') NOT NULL DEFAULT 'VND',
    avatar_url VARCHAR(500) NULL,
    last_login_at TIMESTAMP NULL DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_user_fullname CHECK (CHAR_LENGTH(TRIM(full_name)) > 0),
    INDEX idx_user_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sessions (
    session_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    refresh_token_hash CHAR(64) NOT NULL UNIQUE,
    device_info VARCHAR(255) NULL,
    ip_address VARCHAR(50) NULL,
    status ENUM('ACTIVE', 'REVOKED') NOT NULL DEFAULT 'ACTIVE',
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_session_user_status (user_id, status),
    INDEX idx_session_expires (expires_at),
    CONSTRAINT fk_session_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS email_otps (
    otp_id CHAR(36) PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    otp_code VARCHAR(64) NOT NULL,
    otp_type ENUM('REGISTER', 'LOGIN') NOT NULL,
    full_name VARCHAR(150) NULL,
    attempts INT UNSIGNED NOT NULL DEFAULT 0,
    is_used BOOLEAN NOT NULL DEFAULT FALSE,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_otp_code CHECK (REGEXP_LIKE(otp_code, '^[0-9a-fA-F]{6,64}$')),
    INDEX idx_otp_active (email, is_used, expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_settings (
    setting_key VARCHAR(64) PRIMARY KEY,
    setting_value VARCHAR(255) NOT NULL,
    updated_by CHAR(36) NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_setting_updater FOREIGN KEY (updated_by)
        REFERENCES users (user_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS admin_audit_logs (
    log_id CHAR(36) PRIMARY KEY,
    admin_id CHAR(36) NULL,
    admin_email VARCHAR(255) NOT NULL,
    action VARCHAR(64) NOT NULL,
    target_type VARCHAR(64) NOT NULL,
    target_label VARCHAR(255) NULL,
    detail VARCHAR(500) NULL,
    ip_address VARCHAR(50) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_created (created_at),
    INDEX idx_audit_action (action, created_at),
    CONSTRAINT fk_audit_admin FOREIGN KEY (admin_id)
        REFERENCES users (user_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 2. FINANCE CORE SERVICE DATABASE (finance_db — 6 tables)
-- ============================================================================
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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_wallet_name CHECK (CHAR_LENGTH(TRIM(name)) > 0),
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
    CONSTRAINT fk_recurring_wallet FOREIGN KEY (wallet_id)
        REFERENCES wallets (wallet_id) ON DELETE SET NULL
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
    CONSTRAINT fk_trans_wallet FOREIGN KEY (wallet_id)
        REFERENCES wallets (wallet_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_to_wallet FOREIGN KEY (to_wallet_id)
        REFERENCES wallets (wallet_id) ON DELETE SET NULL,
    CONSTRAINT fk_trans_recurring FOREIGN KEY (recurring_id)
        REFERENCES recurring_rules (recurring_id) ON DELETE SET NULL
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
    CONSTRAINT fk_budget_cycle_budget FOREIGN KEY (budget_id)
        REFERENCES budgets (budget_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS budget_alerts (
    budget_id CHAR(36) NOT NULL,
    period_start DATE NOT NULL DEFAULT '2026-12-01',
    threshold_percent TINYINT UNSIGNED NOT NULL,
    triggered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (budget_id, period_start, threshold_percent),
    CONSTRAINT chk_alert_threshold CHECK (threshold_percent > 0 AND threshold_percent <= 100),
    CONSTRAINT fk_alert_budget FOREIGN KEY (budget_id)
        REFERENCES budgets (budget_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 3. CATEGORY SERVICE DATABASE (category_db — 2 tables)
-- ============================================================================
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
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_category_name CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    INDEX idx_category_active (user_id, is_archived),
    INDEX idx_category_parent (parent_id),
    CONSTRAINT fk_category_parent FOREIGN KEY (parent_id)
        REFERENCES categories (category_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_category_overrides (
    user_id CHAR(36) NOT NULL,
    category_id CHAR(36) NOT NULL,
    name VARCHAR(100) NULL,
    icon VARCHAR(50) NULL,
    color VARCHAR(20) NULL,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, category_id),
    INDEX idx_override_category (category_id),
    CONSTRAINT fk_override_category FOREIGN KEY (category_id)
        REFERENCES categories (category_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 4. ATTACHMENT SERVICE DATABASE (attachment_db — 1 table)
-- ============================================================================
USE attachment_db;

CREATE TABLE IF NOT EXISTS attachments (
    attachment_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    transaction_id CHAR(36) NULL,
    file_name VARCHAR(255) NOT NULL,
    file_type VARCHAR(100) NOT NULL,
    file_size BIGINT UNSIGNED NOT NULL,
    storage_key VARCHAR(500) NOT NULL,
    storage_provider VARCHAR(50) NOT NULL DEFAULT 'MINIO',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_attach_size CHECK (file_size > 0),
    UNIQUE KEY uq_attach_storage_key (storage_key),
    INDEX idx_attach_user (user_id),
    INDEX idx_attach_trans (transaction_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 5. NOTIFICATION SERVICE DATABASE (notification_db — 3 tables)
-- ============================================================================
USE notification_db;

CREATE TABLE IF NOT EXISTS notifications (
    notification_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    type ENUM('BUDGET_WARNING', 'REMINDER', 'SYSTEM') NOT NULL,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    data JSON NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notif_unread (user_id, is_read),
    INDEX idx_notif_user_created (user_id, created_at),
    INDEX idx_notif_type_created (type, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id CHAR(36) PRIMARY KEY,
    email_alerts_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    alert_threshold TINYINT UNSIGNED NOT NULL DEFAULT 80,
    daily_reminder_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    daily_reminder_time CHAR(5) NOT NULL DEFAULT '20:00',
    last_reminded_date DATE NULL DEFAULT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_alert_threshold CHECK (alert_threshold > 0 AND alert_threshold <= 100),
    CONSTRAINT chk_reminder_time CHECK (REGEXP_LIKE(daily_reminder_time, '^([01][0-9]|2[0-3]):[0-5][0-9]$'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_broadcasts (
    broadcast_id CHAR(36) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    recipient_count INT UNSIGNED NOT NULL DEFAULT 0,
    send_email BOOLEAN NOT NULL DEFAULT FALSE,
    sent_by_email VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_broadcast_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
