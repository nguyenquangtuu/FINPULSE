#!/bin/sh
set -eu

validate_secret() {
    name="$1"
    value="$2"
    case "$value" in
        *[!A-Za-z0-9_-]*|'')
            echo "$name must contain only letters, digits, underscores, or hyphens" >&2
            exit 1
            ;;
    esac
    if [ "${#value}" -lt 32 ]; then
        echo "$name must contain at least 32 characters" >&2
        exit 1
    fi
}

validate_secret AUTH_DB_PASSWORD "$AUTH_DB_PASSWORD"
validate_secret FINANCE_DB_PASSWORD "$FINANCE_DB_PASSWORD"
validate_secret CATEGORY_DB_PASSWORD "$CATEGORY_DB_PASSWORD"
validate_secret ATTACHMENT_DB_PASSWORD "$ATTACHMENT_DB_PASSWORD"
validate_secret NOTIFICATION_DB_PASSWORD "$NOTIFICATION_DB_PASSWORD"

MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot <<SQL
CREATE USER IF NOT EXISTS 'finpulse_auth'@'%' IDENTIFIED BY '$AUTH_DB_PASSWORD';
ALTER USER 'finpulse_auth'@'%' IDENTIFIED BY '$AUTH_DB_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON auth_db.* TO 'finpulse_auth'@'%';

CREATE USER IF NOT EXISTS 'finpulse_finance'@'%' IDENTIFIED BY '$FINANCE_DB_PASSWORD';
ALTER USER 'finpulse_finance'@'%' IDENTIFIED BY '$FINANCE_DB_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON finance_db.* TO 'finpulse_finance'@'%';

CREATE USER IF NOT EXISTS 'finpulse_category'@'%' IDENTIFIED BY '$CATEGORY_DB_PASSWORD';
ALTER USER 'finpulse_category'@'%' IDENTIFIED BY '$CATEGORY_DB_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON category_db.* TO 'finpulse_category'@'%';

CREATE USER IF NOT EXISTS 'finpulse_attachment'@'%' IDENTIFIED BY '$ATTACHMENT_DB_PASSWORD';
ALTER USER 'finpulse_attachment'@'%' IDENTIFIED BY '$ATTACHMENT_DB_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON attachment_db.* TO 'finpulse_attachment'@'%';

CREATE USER IF NOT EXISTS 'finpulse_notification'@'%' IDENTIFIED BY '$NOTIFICATION_DB_PASSWORD';
ALTER USER 'finpulse_notification'@'%' IDENTIFIED BY '$NOTIFICATION_DB_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON notification_db.* TO 'finpulse_notification'@'%';
SQL
