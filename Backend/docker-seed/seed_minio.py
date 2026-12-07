"""Idempotent MinIO S3 bucket & object initializer for FINPULSE demo attachments.

Runs automatically via the one-shot `minio-init` container on `docker compose up`,
and can also be run on the host (`MINIO_ENDPOINT=127.0.0.1:9000 python Backend/docker-seed/seed_minio.py`).
"""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
import sys
import time
import boto3
from botocore.client import Config
from botocore.exceptions import ClientError


def get_s3_client(endpoint: str, access_key: str, secret_key: str):
    url = endpoint if endpoint.startswith(("http://", "https://")) else f"http://{endpoint}"
    return boto3.client(
        "s3",
        endpoint_url=url,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def seed_minio_objects() -> int:
    endpoint = os.environ.get("MINIO_ENDPOINT", "127.0.0.1:9000")
    access_key = os.environ.get("MINIO_ACCESS_KEY", "minioadmin")
    secret_key = os.environ.get("MINIO_SECRET_KEY", "miniopassword")
    bucket = os.environ.get("MINIO_BUCKET", "finance-attachments")
    default_root = Path(__file__).resolve().parent / "minio" / bucket
    seed_root = Path(os.environ.get("SEED_ROOT", str(default_root)))

    if not seed_root.exists():
        print(f"[minio-init] Seed directory {seed_root} not found, skipping.")
        return 0

    s3 = get_s3_client(endpoint, access_key, secret_key)

    # Wait up to 45s for MinIO server to accept connections
    connected = False
    for attempt in range(45):
        try:
            buckets = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
            if bucket not in buckets:
                s3.create_bucket(Bucket=bucket)
                print(f"[minio-init] Created bucket '{bucket}'")
            connected = True
            break
        except Exception as exc:
            if attempt == 0:
                print(f"[minio-init] Waiting for MinIO at {endpoint}... ({exc})")
            time.sleep(1)

    if not connected:
        print(f"[minio-init] ERROR: Could not connect to MinIO at {endpoint} after 45s.", file=sys.stderr)
        return 1

    uploaded = 0
    skipped = 0
    for file_path in sorted(seed_root.rglob("*")):
        if not file_path.is_file():
            continue
        key = file_path.relative_to(seed_root).as_posix()
        try:
            s3.head_object(Bucket=bucket, Key=key)
            skipped += 1
            continue
        except ClientError:
            pass

        ctype, _ = mimetypes.guess_type(file_path.name)
        s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=file_path.read_bytes(),
            ContentType=ctype or "application/octet-stream",
        )
        uploaded += 1

    print(f"[minio-init] Ready: uploaded={uploaded}, already_present={skipped} in bucket '{bucket}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(seed_minio_objects())
