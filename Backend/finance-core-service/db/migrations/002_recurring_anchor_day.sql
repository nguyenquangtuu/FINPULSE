USE finance_db;
ALTER TABLE recurring_rules ADD COLUMN anchor_day TINYINT UNSIGNED NULL AFTER frequency;
