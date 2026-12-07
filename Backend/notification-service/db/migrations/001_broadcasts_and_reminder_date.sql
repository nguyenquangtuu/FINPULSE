-- Idempotent migration: add last_reminded_date & system_broadcasts table
USE notification_db;

SET @col_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'notification_db'
      AND TABLE_NAME = 'notification_preferences'
      AND COLUMN_NAME = 'last_reminded_date'
);

SET @ddl := IF(
    @col_exists = 0,
    'ALTER TABLE notification_preferences ADD COLUMN last_reminded_date DATE NULL DEFAULT NULL AFTER daily_reminder_time',
    'SELECT ''notification_preferences.last_reminded_date already exists'' AS note'
);

PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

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
