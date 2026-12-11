SET NAMES utf8mb4;
SET CHARACTER SET utf8mb4;

CREATE DATABASE IF NOT EXISTS integration_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE integration_db;

-- 1. Catalog of Integration Apps (3NF: zero redundant user/provider data)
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

-- 2. Supported Providers Mapping per App (3NF normalized M:N table instead of JSON array)
CREATE TABLE IF NOT EXISTS integration_app_providers (
    app_id VARCHAR(60) NOT NULL,
    provider_code VARCHAR(30) NOT NULL,
    PRIMARY KEY (app_id, provider_code),
    INDEX idx_provider_lookup (provider_code),
    CONSTRAINT fk_app_provider_app FOREIGN KEY (app_id) REFERENCES integration_apps (app_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. User Linked Accounts / Bill Identifiers (1 App -> N Connections; no derived account_masked or provider_name)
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
    status ENUM('ACTIVE', 'PAUSED', 'ERROR', 'NEEDS_RELINK', 'DISCONNECTING') NOT NULL DEFAULT 'ACTIVE',
    auto_record_mode ENUM('AUTO', 'MANUAL') NOT NULL DEFAULT 'MANUAL',
    default_expense_wallet_id CHAR(36) NULL,
    sync_anchor_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_synced_at TIMESTAMP NULL,
    last_sync_error VARCHAR(500) NULL,
    consecutive_failures INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_conn_identifier CHECK (CHAR_LENGTH(TRIM(account_identifier)) > 0),
    UNIQUE KEY uq_user_app_provider_acc (user_id, app_id, provider_scope, account_identifier),
    UNIQUE KEY uq_linked_wallet (linked_wallet_id),
    INDEX idx_conn_user_status (user_id, status),
    INDEX idx_conn_app (app_id),
    CONSTRAINT fk_conn_app FOREIGN KEY (app_id) REFERENCES integration_apps (app_id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. External Data Sync Snapshots (Stores bills/statements pulled or received via Webhook API per connection)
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
    ledger_transaction_id CHAR(36) NULL,
    sync_resolution ENUM('PENDING', 'RECORDED', 'MATCHED_EXISTING', 'IGNORED') NOT NULL DEFAULT 'PENDING',
    notified_state VARCHAR(40) NULL,
    synced_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_conn_ext_item (connection_id, external_item_id),
    INDEX idx_sync_item_conn (connection_id, item_status),
    INDEX idx_sync_ledger_tx (ledger_transaction_id),
    CONSTRAINT fk_sync_item_conn FOREIGN KEY (connection_id) REFERENCES integration_connections (connection_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Seed Default Integration Apps across BANKING, E_WALLET, and UTILITY_BILL
INSERT INTO integration_apps (
    app_id, name, vendor, app_group, driver_key, description, badge_text, brand_color,
    supports_all_providers, creates_wallet, identifier_mask_mode, field_definitions, public_config, is_enabled, display_order
) VALUES
(
    'sepay',
    'SePay Bank Hub',
    'SePay Vietnam',
    'BANKING',
    'COMING_SOON_ADAPTER',
    'Cổng liên kết tự động tài khoản ngân hàng qua chuẩn OAuth Hosted Link & Webhook IPN thời gian thực của SePay.',
    'OAuth & Webhook',
    '#2563EB',
    FALSE,
    TRUE,
    'LAST4',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số tài khoản ngân hàng', 'type', 'digits', 'placeholder', 'VD: 0987654321', 'required', TRUE),
            JSON_OBJECT('key', 'account_holder', 'label', 'Tên chủ tài khoản', 'type', 'text', 'placeholder', 'VD: NGUYEN MINH QUAN', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'client_id', 'label', 'SePay Client ID', 'is_secret', FALSE, 'placeholder', 'BH-SB-...'),
            JSON_OBJECT('key', 'client_secret', 'label', 'SePay Client Secret', 'is_secret', TRUE, 'placeholder', 'Nhập Client Secret'),
            JSON_OBJECT('key', 'webhook_secret', 'label', 'Event Webhook Secret', 'is_secret', TRUE, 'placeholder', 'X-Secret-Key xác thực Webhook'),
            JSON_OBJECT('key', 'ipn_api_key', 'label', 'Transaction IPN API Key', 'is_secret', TRUE, 'placeholder', 'Apikey xác thực biến động số dư')
        )
    ),
    JSON_OBJECT('env', 'sandbox', 'base_url', 'https://bankhub-api-sandbox.sepay.vn/v1'),
    TRUE,
    10
),
(
    'openbanking_vn',
    'OpenBanking Direct',
    'NAPAS Open API',
    'BANKING',
    'OPENBANK_TOKEN_ADAPTER',
    'Liên kết trực tiếp hơn 40 ngân hàng nội địa chuẩn VietQR thông qua ủy quyền Open Banking.',
    '40+ Ngân hàng',
    '#0EA5E9',
    TRUE,
    TRUE,
    'LAST4',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số tài khoản thanh toán', 'type', 'digits', 'placeholder', 'VD: 19038291823011', 'required', TRUE),
            JSON_OBJECT('key', 'account_holder', 'label', 'Chủ tài khoản', 'type', 'text', 'placeholder', 'VD: NGUYEN MINH QUAN', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'client_id', 'label', 'Partner Client ID', 'is_secret', FALSE, 'placeholder', 'OB-FINPULSE-...'),
            JSON_OBJECT('key', 'client_secret', 'label', 'Partner Client Secret', 'is_secret', TRUE, 'placeholder', 'Nhập OAuth2 Client Secret'),
            JSON_OBJECT('key', 'signing_key', 'label', 'JWS Signing Secret', 'is_secret', TRUE, 'placeholder', 'Khóa ký bản tin OpenBanking')
        )
    ),
    JSON_OBJECT('env', 'sandbox', 'base_url', 'https://sandbox.openbanking.vn/v2'),
    TRUE,
    20
),
(
    'casso_webhook',
    'Casso / Webhook Bridge',
    'Casso & Custom Bot',
    'BANKING',
    'COMING_SOON_ADAPTER',
    'Nhận dữ liệu đồng bộ thu chi tự động qua đường dẫn Webhook & khóa bí mật riêng cho từng tài khoản ngân hàng.',
    'Webhook / API Key',
    '#10B981',
    TRUE,
    TRUE,
    'LAST4',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số tài khoản nhận biến động', 'type', 'digits', 'placeholder', 'VD: 0345678910', 'required', TRUE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'api_key', 'label', 'Casso / Bridge API Key', 'is_secret', TRUE, 'placeholder', 'AK_CS_...'),
            JSON_OBJECT('key', 'secure_token', 'label', 'Secure-Token Header', 'is_secret', TRUE, 'placeholder', 'Chuỗi xác thực Webhook')
        )
    ),
    JSON_OBJECT('env', 'production', 'base_url', 'https://oauth.casso.vn/v2'),
    TRUE,
    30
),
(
    'momo_wallet',
    'Ví MoMo',
    'M_Service JSC',
    'E_WALLET',
    'EWALLET_TOKEN_ADAPTER',
    'Liên kết tài khoản Ví điện tử MoMo để đồng bộ số dư ví và lịch sử thanh toán QR, chuyển tiền hàng ngày.',
    'Ví điện tử',
    '#D82D8B',
    FALSE,
    TRUE,
    'MIDDLE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số điện thoại đăng ký MoMo', 'type', 'digits', 'placeholder', 'VD: 0901234567', 'required', TRUE),
            JSON_OBJECT('key', 'account_holder', 'label', 'Tên chủ ví', 'type', 'text', 'placeholder', 'VD: Nguyễn Minh Quân', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'partner_code', 'label', 'MoMo Partner Code', 'is_secret', FALSE, 'placeholder', 'MOMO...'),
            JSON_OBJECT('key', 'access_key', 'label', 'Access Key', 'is_secret', TRUE, 'placeholder', 'Nhập Access Key'),
            JSON_OBJECT('key', 'secret_key', 'label', 'Secret Key', 'is_secret', TRUE, 'placeholder', 'Nhập HMAC Secret Key')
        )
    ),
    JSON_OBJECT('env', 'sandbox', 'base_url', 'https://test-payment.momo.vn/v2'),
    TRUE,
    40
),
(
    'zalopay_wallet',
    'Ví ZaloPay',
    'Zion JSC (VNG)',
    'E_WALLET',
    'EWALLET_TOKEN_ADAPTER',
    'Liên kết tài khoản ZaloPay để tự động theo dõi số dư khả dụng và các giao dịch chi tiêu qua Zalo.',
    'Ví điện tử',
    '#0068FF',
    FALSE,
    TRUE,
    'MIDDLE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Số điện thoại ZaloPay', 'type', 'digits', 'placeholder', 'VD: 0912345678', 'required', TRUE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'app_id_key', 'label', 'ZaloPay App ID', 'is_secret', FALSE, 'placeholder', '2554'),
            JSON_OBJECT('key', 'key1', 'label', 'MAC Key 1', 'is_secret', TRUE, 'placeholder', 'Khóa ký MAC Key 1'),
            JSON_OBJECT('key', 'key2', 'label', 'Callback Key 2', 'is_secret', TRUE, 'placeholder', 'Khóa xác thực Callback Key 2')
        )
    ),
    JSON_OBJECT('env', 'sandbox', 'base_url', 'https://sb-openapi.zalopay.vn/v2'),
    TRUE,
    50
),
(
    'evn_electric',
    'Điện lực EVN',
    'Tập đoàn Điện lực Việt Nam',
    'UTILITY_BILL',
    'EVN_HMAC_ADAPTER',
    'Liên kết một hoặc nhiều Mã khách hàng điện lực (PE/PD/PA...) để kiểm tra tiền điện hàng tháng và đồng bộ trạng thái thanh toán.',
    'Hóa đơn Điện',
    '#F59E0B',
    FALSE,
    FALSE,
    'NONE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Mã khách hàng Điện lực (EVN)', 'type', 'text', 'placeholder', 'VD: PE010029384', 'required', TRUE),
            JSON_OBJECT('key', 'address_note', 'label', 'Địa điểm / Hộ tiêu thụ', 'type', 'text', 'placeholder', 'VD: Nhà riêng Quận 7 / Phòng trọ', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'agency_code', 'label', 'Mã đối tác tra cứu EVN', 'is_secret', FALSE, 'placeholder', 'EVN_FINPULSE'),
            JSON_OBJECT('key', 'api_secret', 'label', 'EVN Gateway Secret', 'is_secret', TRUE, 'placeholder', 'Khóa bí mật cổng tra cứu hóa đơn')
        )
    ),
    JSON_OBJECT('biller_type', 'ELECTRICITY', 'region', 'Toàn quốc'),
    TRUE,
    60
),
(
    'sawaco_water',
    'Cấp nước Đô thị',
    'SAWACO / CleanWater',
    'UTILITY_BILL',
    'SAWACO_XML_ADAPTER',
    'Theo dõi chỉ số tiêu thụ m³, số tiền hóa đơn nước từng kỳ và trạng thái đã đóng hay chưa đóng.',
    'Hóa đơn Nước',
    '#06B6D4',
    FALSE,
    FALSE,
    'NONE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Danh bộ / Mã khách hàng Nước', 'type', 'text', 'placeholder', 'VD: 13092837461', 'required', TRUE),
            JSON_OBJECT('key', 'address_note', 'label', 'Ghi chú hộ tiêu thụ', 'type', 'text', 'placeholder', 'VD: Nước sinh hoạt gia đình', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'api_token', 'label', 'Water Billing API Token', 'is_secret', TRUE, 'placeholder', 'Token kết nối tra cứu danh bộ')
        )
    ),
    JSON_OBJECT('biller_type', 'WATER', 'region', 'Toàn quốc'),
    TRUE,
    70
),
(
    'fpt_internet',
    'Internet & Truyền hình',
    'FPT / VNPT / Viettel Telecom',
    'UTILITY_BILL',
    'FPT_OAUTH_ADAPTER',
    'Liên kết mã hợp đồng cước Internet cáp quang & truyền hình để tự động kiểm tra cước phí hàng tháng.',
    'Viễn thông',
    '#EA580C',
    FALSE,
    FALSE,
    'NONE',
    JSON_OBJECT(
        'link_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'account_identifier', 'label', 'Mã hợp đồng Internet', 'type', 'text', 'placeholder', 'VD: SGN829104', 'required', TRUE),
            JSON_OBJECT('key', 'isp_name', 'label', 'Nhà mạng (FPT / VNPT / Viettel)', 'type', 'text', 'placeholder', 'VD: FPT Telecom', 'required', FALSE)
        ),
        'secret_fields', JSON_ARRAY(
            JSON_OBJECT('key', 'telecom_api_key', 'label', 'Telecom Lookup API Key', 'is_secret', TRUE, 'placeholder', 'Khóa tra cứu cước viễn thông')
        )
    ),
    JSON_OBJECT('biller_type', 'INTERNET', 'region', 'Toàn quốc'),
    TRUE,
    80
),
(
    'tdtu_tuition',
    'Học phí Đại học TDTU',
    'Ton Duc Thang University (iBanking SOA)',
    'UTILITY_BILL',
    'TDTU_TUITION_ADAPTER',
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
),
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
    name = VALUES(name),
    driver_key = VALUES(driver_key),
    description = VALUES(description);

-- Seed 3NF Supported Providers for specific apps
-- SePay Bank Hub supported Vietnamese banks (matching accountCatalog.json codes)
INSERT IGNORE INTO integration_app_providers (app_id, provider_code) VALUES
('sepay', 'MB'),
('sepay', 'VCB'),
('sepay', 'ICB'),
('sepay', 'BIDV'),
('sepay', 'ACB'),
('sepay', 'TCB'),
('sepay', 'VPB'),
('sepay', 'TPB'),
('sepay', 'STB'),
('sepay', 'MSB'),
('sepay', 'OCB'),
('sepay', 'VIB'),
('sepay', 'HDB'),
('sepay', 'KLB'),
-- E-Wallet specific providers
('momo_wallet', 'MOMO'),
('zalopay_wallet', 'ZALOPAY');
