"""Idempotent MySQL schema migration runner for existing FINPULSE Docker volumes.

Applies all `Backend/*/db/migrations/*.sql` scripts and performance index additions
safely against an already-initialized MySQL volume on every `docker compose up`.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time


MIGRATION_DIRS = [
    "auth-service/db/migrations",
    "finance-core-service/db/migrations",
    "category-service/db/migrations",
    "attachment-service/db/migrations",
    "notification-service/db/migrations",
    "integration-service/db/migrations",
]

BOOTSTRAP_SQL_FILES = [
    "integration-service/db/init.sql",
]

EXTRA_IDEMPOTENT_SQL = """
USE finance_db;
SET @idx1 := (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'finance_db' AND TABLE_NAME = 'transactions' AND INDEX_NAME = 'idx_trans_to_wallet'
);
SET @sql1 := IF(@idx1 = 0, 'ALTER TABLE transactions ADD INDEX idx_trans_to_wallet (user_id, to_wallet_id)', 'SELECT 1');
PREPARE s1 FROM @sql1;
EXECUTE s1;
DEALLOCATE PREPARE s1;

USE notification_db;
SET @idx2 := (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'notification_db' AND TABLE_NAME = 'notifications' AND INDEX_NAME = 'idx_notif_type_created'
);
SET @sql2 := IF(@idx2 = 0, 'ALTER TABLE notifications ADD INDEX idx_notif_type_created (type, created_at)', 'SELECT 1');
PREPARE s2 FROM @sql2;
EXECUTE s2;
DEALLOCATE PREPARE s2;
"""


def _load_dotenv(filepath: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not filepath.exists():
        return values
    for raw_line in filepath.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def _split_sql_statements(sql_text: str) -> list[str]:
    clean_lines = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        clean_lines.append(line)
    joined = "\n".join(clean_lines)
    return [stmt.strip() for stmt in joined.split(";") if stmt.strip()]


def run_migrations() -> int:
    root_dir = Path(os.environ.get("BACKEND_MOUNT", str(Path(__file__).resolve().parents[1])))
    dotenv = _load_dotenv(root_dir / ".env")
    host = os.environ.get("MYSQL_HOST") or dotenv.get("MYSQL_HOST", "127.0.0.1")
    port = int(os.environ.get("MYSQL_PORT") or dotenv.get("MYSQL_PORT", "8552"))
    user = os.environ.get("MYSQL_USER", "root")
    password = os.environ.get("MYSQL_PASSWORD") or dotenv.get("MYSQL_ROOT_PASSWORD", "")

    try:
        import pymysql  # type: ignore
    except ImportError:
        print("[db-migrate] PyMySQL not available in this Python environment.", file=sys.stderr)
        return 1

    conn = None
    for attempt in range(45):
        try:
            conn = pymysql.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                charset="utf8mb4",
                autocommit=True,
            )
            break
        except Exception as exc:
            if attempt == 0:
                print(f"[db-migrate] Waiting for MySQL at {host}:{port}... ({exc})")
            time.sleep(1)

    if conn is None:
        print(f"[db-migrate] ERROR: Could not connect to MySQL at {host}:{port}", file=sys.stderr)
        return 1

    applied = 0
    try:
        with conn.cursor() as cur:
            for rel_boot in BOOTSTRAP_SQL_FILES:
                bfile = root_dir / rel_boot
                if bfile.exists():
                    for stmt in _split_sql_statements(bfile.read_text(encoding="utf-8")):
                        cur.execute(stmt)
                    print(f"[db-migrate] Bootstrapped {rel_boot}")

            grants_file = root_dir / "scripts/db_grants.sql"
            if grants_file.exists():
                for stmt in _split_sql_statements(grants_file.read_text(encoding="utf-8")):
                    cur.execute(stmt)
                print("[db-migrate] Verified scripts/db_grants.sql")

            for rel_dir in MIGRATION_DIRS:
                mdir = root_dir / rel_dir
                if not mdir.exists():
                    continue
                for sql_file in sorted(mdir.glob("*.sql")):
                    sql_text = sql_file.read_text(encoding="utf-8")
                    statements = _split_sql_statements(sql_text)
                    if statements:
                        for stmt in statements:
                            cur.execute(stmt)
                        applied += 1
                        print(f"[db-migrate] Applied {rel_dir}/{sql_file.name}")

            for stmt in _split_sql_statements(EXTRA_IDEMPOTENT_SQL):
                cur.execute(stmt)
            print(f"[db-migrate] Completed ({applied} migration file(s) + index checks verified).")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_migrations())
