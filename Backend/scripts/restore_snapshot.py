"""Khôi phục nhanh dữ liệu Demo chuẩn (5 MySQL DB + 5 hóa đơn MinIO) trên máy đã có sẵn Docker volume cũ.

Lưu ý:
- Với máy mới (hoặc sau khi chạy `docker compose down -v`), `docker compose up -d --build` đã TỰ ĐỘNG
  nạp toàn bộ dữ liệu này qua `/docker-entrypoint-initdb.d/07-demo-snapshot.sql` và `minio-init`.
- Script này chỉ dành cho thành viên nhóm đang giữ Docker volume cũ hoặc muốn reset dữ liệu demo về trạng thái gốc
  trong 2 giây mà không cần xóa/dựng lại container.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
SQL_FILE = BACKEND_DIR / "docker-seed" / "07-demo-snapshot.sql"
SEED_MINIO_SCRIPT = BACKEND_DIR / "docker-seed" / "seed_minio.py"


def main() -> int:
    if not SQL_FILE.exists():
        print(f"[ERROR] Không tìm thấy file snapshot: {SQL_FILE}", file=sys.stderr)
        return 1

    mysql_pass = os.environ.get("MYSQL_ROOT_PASSWORD", "rootpassword")
    print("[1/2] Đang nạp lại snapshot 5 MySQL Databases vào container mysql...")
    proc = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            "mysql",
            "mysql",
            "-uroot",
            f"-p{mysql_pass}",
            "--default-character-set=utf8mb4",
        ],
        input=SQL_FILE.read_bytes(),
    )
    if proc.returncode != 0:
        print("[ERROR] Nạp MySQL snapshot thất bại. Hãy chắc chắn container mysql đang chạy.", file=sys.stderr)
        return proc.returncode

    print("[2/2] Đang đồng bộ 5 tệp chứng từ mẫu vào MinIO (finance-attachments)...")
    env = os.environ.copy()
    env.setdefault("MINIO_ENDPOINT", "127.0.0.1:9000")
    rc = subprocess.call([sys.executable, str(SEED_MINIO_SCRIPT)], env=env)
    if rc != 0:
        return rc

    print("Hoàn tất! Hệ thống đã sẵn sàng với dữ liệu chuẩn (admin@gmail.com / public@gmail.com).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
