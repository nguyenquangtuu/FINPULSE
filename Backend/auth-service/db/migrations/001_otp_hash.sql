-- Idempotent migration: widen email_otps.otp_code to VARCHAR(64) for HMAC-SHA256 digests
USE auth_db;

SET @chk_exists := (
    SELECT COUNT(*)
    FROM information_schema.TABLE_CONSTRAINTS
    WHERE CONSTRAINT_SCHEMA = 'auth_db'
      AND TABLE_NAME = 'email_otps'
      AND CONSTRAINT_NAME = 'chk_otp_code'
      AND CONSTRAINT_TYPE = 'CHECK'
);
SET @drop_chk := IF(
    @chk_exists > 0,
    'ALTER TABLE email_otps DROP CHECK chk_otp_code',
    'SELECT 1'
);
PREPARE stmt1 FROM @drop_chk;
EXECUTE stmt1;
DEALLOCATE PREPARE stmt1;

ALTER TABLE email_otps MODIFY otp_code VARCHAR(64) NOT NULL;
ALTER TABLE email_otps ADD CONSTRAINT chk_otp_code CHECK (REGEXP_LIKE(otp_code, '^[0-9a-fA-F]{6,64}$'));
