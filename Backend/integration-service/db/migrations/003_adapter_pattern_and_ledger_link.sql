-- Idempotent migration for Adapter Pattern & Ledger Transaction Link (3NF preserved)
USE integration_db;

SET @col_exists := (
    SELECT COUNT(*)
    FROM INFORMATION_SCHEMA.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'integration_synced_items'
      AND COLUMN_NAME = 'ledger_transaction_id'
);
SET @alter_sql := IF(
    @col_exists = 0,
    'ALTER TABLE integration_synced_items ADD COLUMN ledger_transaction_id CHAR(36) NULL AFTER raw_payload, ADD INDEX idx_sync_ledger_tx (ledger_transaction_id)',
    'SELECT 1'
);
PREPARE stmt FROM @alter_sql;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Upgrade built-in apps to clean protocol-specific Adapter keys
UPDATE integration_apps SET driver_key = 'EVN_HMAC_ADAPTER' WHERE app_id = 'evn_electric';
UPDATE integration_apps SET driver_key = 'SAWACO_XML_ADAPTER' WHERE app_id = 'sawaco_water';
UPDATE integration_apps SET driver_key = 'FPT_OAUTH_ADAPTER' WHERE app_id = 'fpt_internet';
UPDATE integration_apps SET driver_key = 'TDTU_TUITION_ADAPTER' WHERE app_id = 'tdtu_tuition';
UPDATE integration_apps SET driver_key = 'OPENBANK_TOKEN_ADAPTER' WHERE app_id = 'openbanking_vn';
UPDATE integration_apps SET driver_key = 'EWALLET_TOKEN_ADAPTER' WHERE app_id IN ('momo_wallet', 'zalopay_wallet');
UPDATE integration_apps SET driver_key = 'COMING_SOON_ADAPTER' WHERE app_id IN ('sepay', 'casso_webhook');

-- Seed Coming-Soon showcase apps so catalog displays realistic Ready vs. Đang cập nhật ecosystem
INSERT INTO integration_apps (
    app_id, name, vendor, app_group, driver_key, description, badge_text, brand_color,
    supports_all_providers, creates_wallet, identifier_mask_mode, field_definitions, public_config, is_enabled, display_order
) VALUES
(
    'shopeepay_wallet',
    'Ví ShopeePay',
    'AirPay / SeaMoney Vietnam',
    'E_WALLET',
    'COMING_SOON_ADAPTER',
    'Liên kết Ví ShopeePay để tự động đồng bộ lịch sử thanh toán đơn hàng Shopee và chi tiêu QR.',
    'Đang cập nhật',
    '#EE4D2D',
    FALSE,
    TRUE,
    'MIDDLE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số điện thoại ShopeePay', 'type', 'digits', 'placeholder', 'VD: 0938123456', 'required', TRUE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'client_id', 'label', 'ShopeePay Client ID', 'is_secret', FALSE, 'placeholder', ''),
            JSON_OBJECT('key', 'client_secret', 'label', 'ShopeePay Secret', 'is_secret', TRUE, 'placeholder', '')
        )
    ),
    JSON_OBJECT('env', 'coming_soon'),
    TRUE,
    52
),
(
    'viettel_money',
    'Viettel Money',
    'Tổng Công ty Dịch vụ Số Viettel',
    'E_WALLET',
    'COMING_SOON_ADAPTER',
    'Đồng bộ tài khoản tiền di động Mobile Money và thanh toán dịch vụ viễn thông Viettel.',
    'Đang cập nhật',
    '#E11D48',
    FALSE,
    TRUE,
    'MIDDLE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số điện thoại Viettel Money', 'type', 'digits', 'placeholder', 'VD: 0988123456', 'required', TRUE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'partner_code', 'label', 'Viettel Partner Code', 'is_secret', FALSE, 'placeholder', ''),
            JSON_OBJECT('key', 'secret_key', 'label', 'Viettel RSA/HMAC Key', 'is_secret', TRUE, 'placeholder', '')
        )
    ),
    JSON_OBJECT('env', 'coming_soon'),
    TRUE,
    54
)
ON DUPLICATE KEY UPDATE
    driver_key = VALUES(driver_key),
    badge_text = VALUES(badge_text);
