-- Idempotent migration for existing MySQL volumes to ensure integration_db and its 3NF tables exist
SET NAMES utf8mb4;
CREATE DATABASE IF NOT EXISTS integration_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE integration_db;

CREATE TABLE IF NOT EXISTS integration_apps (
    app_id VARCHAR(60) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    vendor VARCHAR(100) NOT NULL DEFAULT 'FINPULSE Hub',
    app_group ENUM('BANKING', 'E_WALLET', 'UTILITY_BILL') NOT NULL DEFAULT 'BANKING',
    driver_key VARCHAR(50) NOT NULL DEFAULT 'GENERIC_DRIVER',
    description TEXT NULL,
    badge_text VARCHAR(50) NULL,
    brand_color VARCHAR(20) NOT NULL DEFAULT '#10B981',
    logo_object_key VARCHAR(255) NULL,
    supports_all_providers BOOLEAN NOT NULL DEFAULT FALSE,
    creates_wallet BOOLEAN NOT NULL DEFAULT TRUE,
    identifier_mask_mode ENUM('LAST4', 'MIDDLE', 'NONE') NOT NULL DEFAULT 'LAST4',
    field_definitions JSON NOT NULL,
    public_config JSON NULL,
    encrypted_secrets TEXT NULL,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    display_order INT NOT NULL DEFAULT 100,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_app_name CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    INDEX idx_app_group_order (is_enabled, app_group, display_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS integration_app_providers (
    app_id VARCHAR(60) NOT NULL,
    provider_code VARCHAR(30) NOT NULL,
    PRIMARY KEY (app_id, provider_code),
    INDEX idx_provider_lookup (provider_code),
    CONSTRAINT fk_app_provider_app FOREIGN KEY (app_id) REFERENCES integration_apps (app_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS integration_connections (
    connection_id CHAR(36) PRIMARY KEY,
    user_id CHAR(36) NOT NULL,
    app_id VARCHAR(60) NOT NULL,
    provider_code VARCHAR(30) NULL,
    provider_scope VARCHAR(30) GENERATED ALWAYS AS (COALESCE(provider_code, '')) STORED,
    account_identifier VARCHAR(80) NOT NULL,
    label VARCHAR(120) NULL,
    linked_wallet_id CHAR(36) NULL,
    metadata JSON NULL,
    encrypted_credentials TEXT NULL,
    status ENUM('ACTIVE', 'PAUSED') NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_conn_identifier CHECK (CHAR_LENGTH(TRIM(account_identifier)) > 0),
    UNIQUE KEY uq_user_app_provider_acc (user_id, app_id, provider_scope, account_identifier),
    UNIQUE KEY uq_linked_wallet (linked_wallet_id),
    INDEX idx_conn_user_status (user_id, status),
    INDEX idx_conn_app (app_id),
    CONSTRAINT fk_conn_app FOREIGN KEY (app_id) REFERENCES integration_apps (app_id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
