-- Least-Privilege Database-per-Service Users (SOA Isolation)
SET NAMES utf8mb4;

CREATE USER IF NOT EXISTS 'auth_svc'@'%' IDENTIFIED BY 'finpulse_auth_db_pass_2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON auth_db.* TO 'auth_svc'@'%';

CREATE USER IF NOT EXISTS 'finance_svc'@'%' IDENTIFIED BY 'finpulse_finance_db_pass_2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON finance_db.* TO 'finance_svc'@'%';

CREATE USER IF NOT EXISTS 'category_svc'@'%' IDENTIFIED BY 'finpulse_category_db_pass_2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON category_db.* TO 'category_svc'@'%';

CREATE USER IF NOT EXISTS 'attachment_svc'@'%' IDENTIFIED BY 'finpulse_attachment_db_pass_2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON attachment_db.* TO 'attachment_svc'@'%';

CREATE USER IF NOT EXISTS 'notification_svc'@'%' IDENTIFIED BY 'finpulse_notification_db_pass_2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON notification_db.* TO 'notification_svc'@'%';

CREATE USER IF NOT EXISTS 'integration_svc'@'%' IDENTIFIED BY 'finpulse_integration_db_pass_2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON integration_db.* TO 'integration_svc'@'%';

FLUSH PRIVILEGES;
