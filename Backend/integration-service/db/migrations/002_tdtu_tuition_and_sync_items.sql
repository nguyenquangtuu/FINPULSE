-- Idempotent migration for integration_synced_items and tdtu_tuition seed app
SET NAMES utf8mb4;
USE integration_db;

CREATE TABLE IF NOT EXISTS integration_synced_items (
    item_id CHAR(36) PRIMARY KEY,
    connection_id CHAR(36) NOT NULL,
    external_item_id VARCHAR(100) NOT NULL,
    item_kind ENUM('BILL', 'TRANSACTION') NOT NULL DEFAULT 'BILL',
    title VARCHAR(255) NOT NULL,
    period_label VARCHAR(60) NULL,
    amount DECIMAL(15, 2) NOT NULL,
    item_status VARCHAR(30) NOT NULL DEFAULT 'UNPAID',
    occurred_or_due_at VARCHAR(40) NULL,
    raw_payload JSON NULL,
    synced_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_conn_ext_item (connection_id, external_item_id),
    INDEX idx_sync_item_conn (connection_id, item_status),
    CONSTRAINT fk_sync_item_conn FOREIGN KEY (connection_id) REFERENCES integration_connections (connection_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO integration_apps (
    app_id, name, vendor, app_group, driver_key, description, badge_text, brand_color,
    supports_all_providers, creates_wallet, identifier_mask_mode, field_definitions, public_config, is_enabled, display_order
) VALUES (
    'tdtu_tuition',
    'Học phí Đại học TDTU',
    'Ton Duc Thang University (iBanking SOA)',
    'UTILITY_BILL',
    'TDTU_TUITION_DRIVER',
    'Liên kết Mã số sinh viên (MSSV) để tra cứu công nợ học phí theo học kỳ và nhận trạng thái gạch nợ qua API.',
    'Học phí ĐH',
    '#004C99',
    FALSE,
    FALSE,
    'NONE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Mã số sinh viên (MSSV)', 'type', 'text', 'placeholder', 'VD: 521H0001, 521H0003...', 'required', TRUE),
            JSON_OBJECT('key', 'student_note', 'label', 'Họ tên / Ghi chú sinh viên', 'type', 'text', 'placeholder', 'VD: Nguyễn Văn An - CNTT', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'partner_id', 'label', 'TDTU Partner Client ID', 'is_secret', FALSE, 'placeholder', 'FINPULSE_PARTNER'),
            JSON_OBJECT('key', 'partner_secret', 'label', 'TDTU Partner Secret', 'is_secret', TRUE, 'placeholder', 'tdtu_tuition_partner_secret_2026'),
            JSON_OBJECT('key', 'webhook_secret', 'label', 'Inbound Push Secret', 'is_secret', TRUE, 'placeholder', 'finpulse_tdtu_push_secret_2026')
        )
    ),
    JSON_OBJECT('env', 'sandbox', 'base_url', 'http://host.docker.internal:8877', 'biller_type', 'TUITION'),
    TRUE,
    55
) ON DUPLICATE KEY UPDATE
    name = VALUES(name),
    driver_key = VALUES(driver_key);
