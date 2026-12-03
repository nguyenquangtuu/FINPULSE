-- Migration: thêm cột lưu số tài khoản ngân hàng / ví điện tử cho bảng wallets.
-- Idempotent: chạy lại nhiều lần không lỗi.
-- Copy this file into the MySQL container, connect with `mysql -uroot -p`,
-- then execute it with `SOURCE /tmp/001_wallet_account_number.sql;`.

USE finance_db;

SET @col_exists := (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'finance_db'
      AND TABLE_NAME = 'wallets'
      AND COLUMN_NAME = 'account_number'
);

SET @ddl := IF(
    @col_exists = 0,
    'ALTER TABLE wallets ADD COLUMN account_number VARCHAR(32) NULL AFTER color',
    'SELECT ''wallets.account_number đã tồn tại — bỏ qua'' AS note'
);

PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;