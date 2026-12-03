USE notification_db;

SET @has_dedupe_key = (
    SELECT COUNT(*)
    FROM information_schema.columns
    WHERE table_schema = DATABASE()
      AND table_name = 'notifications'
      AND column_name = 'dedupe_key'
);
SET @migration = IF(
    @has_dedupe_key = 0,
    'ALTER TABLE notifications ADD COLUMN dedupe_key VARCHAR(120) NULL',
    'SELECT 1'
);
PREPARE migration_statement FROM @migration;
EXECUTE migration_statement;
DEALLOCATE PREPARE migration_statement;

SET @has_dedupe_index = (
    SELECT COUNT(*)
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'notifications'
      AND index_name = 'uq_notifications_dedupe_key'
);
SET @migration = IF(
    @has_dedupe_index = 0,
    'CREATE UNIQUE INDEX uq_notifications_dedupe_key ON notifications (dedupe_key)',
    'SELECT 1'
);
PREPARE migration_statement FROM @migration;
EXECUTE migration_statement;
DEALLOCATE PREPARE migration_statement;

SET @has_timezone = (
    SELECT COUNT(*)
    FROM information_schema.columns
    WHERE table_schema = DATABASE()
      AND table_name = 'notification_preferences'
      AND column_name = 'timezone'
);
SET @migration = IF(
    @has_timezone = 0,
    'ALTER TABLE notification_preferences ADD COLUMN timezone VARCHAR(64) NOT NULL DEFAULT ''Asia/Ho_Chi_Minh''',
    'SELECT 1'
);
PREPARE migration_statement FROM @migration;
EXECUTE migration_statement;
DEALLOCATE PREPARE migration_statement;
