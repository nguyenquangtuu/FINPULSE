SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;

USE integration_db;

-- Expand status ENUM to track sync errors, relink requirement, and in-flight disconnect saga
ALTER TABLE integration_connections
    MODIFY COLUMN status ENUM('ACTIVE', 'PAUSED', 'ERROR', 'NEEDS_RELINK', 'DISCONNECTING') NOT NULL DEFAULT 'ACTIVE';

SET @col_last_synced := (
    SELECT COUNT(*)
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'integration_connections'
      AND COLUMN_NAME = 'last_synced_at'
);
SET @sql_last_synced := IF(
    @col_last_synced = 0,
    'ALTER TABLE integration_connections ADD COLUMN last_synced_at TIMESTAMP NULL AFTER status',
    'SELECT 1'
);
PREPARE stmt FROM @sql_last_synced;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_last_err := (
    SELECT COUNT(*)
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'integration_connections'
      AND COLUMN_NAME = 'last_sync_error'
);
SET @sql_last_err := IF(
    @col_last_err = 0,
    'ALTER TABLE integration_connections ADD COLUMN last_sync_error VARCHAR(500) NULL AFTER last_synced_at',
    'SELECT 1'
);
PREPARE stmt FROM @sql_last_err;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

SET @col_failures := (
    SELECT COUNT(*)
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'integration_connections'
      AND COLUMN_NAME = 'consecutive_failures'
);
SET @sql_failures := IF(
    @col_failures = 0,
    'ALTER TABLE integration_connections ADD COLUMN consecutive_failures INT NOT NULL DEFAULT 0 AFTER last_sync_error',
    'SELECT 1'
);
PREPARE stmt FROM @sql_failures;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;
