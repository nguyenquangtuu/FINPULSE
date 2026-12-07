USE auth_db;
ALTER TABLE email_otps DROP CHECK chk_otp_code;
ALTER TABLE email_otps MODIFY otp_code VARCHAR(64) NOT NULL;
ALTER TABLE email_otps ADD CONSTRAINT chk_otp_code CHECK (REGEXP_LIKE(otp_code, '^[0-9a-fA-F]{6,64}$'));
