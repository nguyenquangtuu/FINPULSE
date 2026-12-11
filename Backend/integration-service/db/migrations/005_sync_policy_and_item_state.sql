SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;

USE integration_db;

-- 1. Connection-level auto-record policy & sync anchor timestamp
SET @c1 := (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'integration_connections' AND COLUMN_NAME = 'auto_record_mode'
);
SET @s1 := IF(@c1 = 0, "ALTER TABLE integration_connections ADD COLUMN auto_record_mode ENUM('AUTO', 'MANUAL') NOT NULL DEFAULT 'MANUAL' AFTER status", 'SELECT 1');
PREPARE stmt FROM @s1; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @c2 := (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'integration_connections' AND COLUMN_NAME = 'default_expense_wallet_id'
);
SET @s2 := IF(@c2 = 0, 'ALTER TABLE integration_connections ADD COLUMN default_expense_wallet_id CHAR(36) NULL AFTER auto_record_mode', 'SELECT 1');
PREPARE stmt FROM @s2; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @c3 := (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'integration_connections' AND COLUMN_NAME = 'sync_anchor_at'
);
SET @s3 := IF(@c3 = 0, 'ALTER TABLE integration_connections ADD COLUMN sync_anchor_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP AFTER default_expense_wallet_id', 'SELECT 1');
PREPARE stmt FROM @s3; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 2. Item-level resolution state & notification dedup marker
SET @c4 := (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'integration_synced_items' AND COLUMN_NAME = 'sync_resolution'
);
SET @s4 := IF(@c4 = 0, "ALTER TABLE integration_synced_items ADD COLUMN sync_resolution ENUM('PENDING', 'RECORDED', 'MATCHED_EXISTING', 'IGNORED') NOT NULL DEFAULT 'PENDING' AFTER ledger_transaction_id", 'SELECT 1');
PREPARE stmt FROM @s4; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @c5 := (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'integration_synced_items' AND COLUMN_NAME = 'notified_state'
);
SET @s5 := IF(@c5 = 0, 'ALTER TABLE integration_synced_items ADD COLUMN notified_state VARCHAR(40) NULL AFTER sync_resolution', 'SELECT 1');
PREPARE stmt FROM @s5; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- Backfill already-recorded items cleanly
UPDATE integration_synced_items
SET sync_resolution = 'RECORDED'
WHERE ledger_transaction_id IS NOT NULL AND sync_resolution = 'PENDING';
