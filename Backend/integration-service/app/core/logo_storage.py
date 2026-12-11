import asyncio
import logging
from pathlib import Path
import re
from typing import Dict, Optional, Tuple
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("integration-service.logo_storage")

MAX_LOGO_BYTES = 5 * 1024 * 1024  # 5 MB
BUNDLED_LOGOS_DIR = Path(__file__).resolve().parent.parent / "assets" / "logos"
OFFICIAL_SEED_PREFIX = "app-logos/official-"

# Default crisp vector badges seeded into MinIO S3 on startup for the 8 built-in apps
DEFAULT_APP_SVG_SPECS: Dict[str, Tuple[str, str, str]] = {
    "sepay": ("#1D4ED8", "#3B82F6", "SP"),
    "openbanking_vn": ("#0369A1", "#0EA5E9", "OB"),
    "casso_webhook": ("#047857", "#10B981", "WH"),
    "momo_wallet": ("#A50064", "#D82D8B", "MM"),
    "zalopay_wallet": ("#0052CC", "#0068FF", "ZP"),
    "evn_electric": ("#D97706", "#F59E0B", "EVN"),
    "sawaco_water": ("#0E7490", "#06B6D4", "H2O"),
    "fpt_internet": ("#C2410C", "#EA580C", "ISP"),
    "tdtu_tuition": ("#004C99", "#E11D48", "TDTU"),
    "shopeepay_wallet": ("#EE4D2D", "#FF7337", "SPay"),
    "viettel_money": ("#E11D48", "#BE123C", "VTM"),
}


def build_default_app_svg(c1: str, c2: str, text: str) -> bytes:
    font_size = "32" if len(text) <= 2 else "24"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" width="96" height="96">
  <defs>
    <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="88" height="88" rx="22" fill="url(#g)"/>
  <circle cx="74" cy="22" r="18" fill="#ffffff" fill-opacity="0.12"/>
  <text x="48" y="58" text-anchor="middle" fill="#ffffff" font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif" font-weight="800" font-size="{font_size}" letter-spacing="0.5">{text}</text>
</svg>"""
    return svg.encode("utf-8")


def detect_safe_image_mime(data: bytes) -> Optional[Tuple[str, str]]:
    """Validates image Magic Bytes (PNG, JPEG, WEBP, or sanitized script-free SVG)."""
    if not data:
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/png", "png")
    if data.startswith(b"\xff\xd8\xff"):
        return ("image/jpeg", "jpg")
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ("image/webp", "webp")

    # Safe SVG inspection (reject any script/onload/foreignObject/javascript:)
    head = data[:4096].lstrip()
    if head.startswith((b"<svg", b"<?xml")):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return None
        lowered = text.lower()
        if "<svg" not in lowered or "</svg>" not in lowered:
            return None
        dangerous_patterns = (
            r"<\s*script",
            r"javascript\s*:",
            r"\bon[a-z]+\s*=",
            r"<\s*foreignobject",
            r"<\s*iframe",
        )
        if any(re.search(pat, lowered) for pat in dangerous_patterns):
            return None
        return ("image/svg+xml", "svg")
    return None


def _get_s3_client():
    import boto3
    from botocore.client import Config

    scheme = "https" if settings.MINIO_SECURE else "http"
    endpoint = settings.MINIO_ENDPOINT
    if not endpoint.startswith(("http://", "https://")):
        endpoint = f"{scheme}://{endpoint}"
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=settings.MINIO_ACCESS_KEY,
        aws_secret_access_key=settings.MINIO_SECRET_KEY,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def _ensure_bucket_sync(s3) -> None:
    buckets = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
    if settings.MINIO_BUCKET not in buckets:
        s3.create_bucket(Bucket=settings.MINIO_BUCKET)


def _upload_logo_sync(object_key: str, raw_bytes: bytes, mime_type: str) -> str:
    s3 = _get_s3_client()
    _ensure_bucket_sync(s3)
    s3.put_object(
        Bucket=settings.MINIO_BUCKET,
        Key=object_key,
        Body=raw_bytes,
        ContentType=mime_type,
    )
    return object_key


def _fetch_logo_sync(object_key: str) -> Tuple[bytes, str]:
    from botocore.exceptions import ClientError

    s3 = _get_s3_client()
    try:
        obj = s3.get_object(Bucket=settings.MINIO_BUCKET, Key=object_key)
        body = obj["Body"].read()
        ctype = obj.get("ContentType") or "image/png"
        return body, ctype
    except ClientError as exc:
        raise AppError("LOGO_NOT_FOUND", "Không tìm thấy ảnh biểu tượng ứng dụng trên kho lưu trữ", status_code=404) from exc


async def upload_app_logo_bytes(app_id: str, raw_bytes: bytes) -> Tuple[str, str]:
    if len(raw_bytes) > MAX_LOGO_BYTES:
        raise AppError("LOGO_TOO_LARGE", "Ảnh biểu tượng ứng dụng không được vượt quá 5MB", status_code=400)
    detected = detect_safe_image_mime(raw_bytes)
    if not detected:
        raise AppError(
            "INVALID_IMAGE_FORMAT",
            "Định dạng ảnh không hợp lệ hoặc không an toàn (chỉ chấp nhận PNG, JPG, WEBP, SVG sạch)",
            status_code=400,
        )
    mime_type, ext = detected
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", app_id) or "app"
    object_key = f"app-logos/{safe_id}.{ext}"
    await asyncio.to_thread(_upload_logo_sync, object_key, raw_bytes, mime_type)
    return object_key, mime_type


async def fetch_app_logo_bytes(object_key: str) -> Tuple[bytes, str]:
    return await asyncio.to_thread(_fetch_logo_sync, object_key)


def load_bundled_official_logo(app_id: str) -> Optional[Tuple[bytes, str, str]]:
    if not BUNDLED_LOGOS_DIR.exists():
        return None
    for ext in ("svg", "png", "webp", "jpg"):
        candidate = BUNDLED_LOGOS_DIR / f"{app_id}.{ext}"
        if candidate.is_file():
            raw = candidate.read_bytes()
            detected = detect_safe_image_mime(raw)
            if detected:
                mime_type, clean_ext = detected
                return raw, mime_type, clean_ext
    return None


async def ensure_default_app_logos_in_minio(apps_list: list[dict]) -> Dict[str, str]:
    """Seeds authentic bundled brand logos into MinIO S3 (upgrading legacy placeholder SVGs automatically)."""
    seeded: Dict[str, str] = {}
    for app in apps_list:
        app_id = app["app_id"]
        cur_key = app.get("logo_object_key") or ""
        bundled = load_bundled_official_logo(app_id)

        # Upgrade any missing logo or legacy initial placeholder `app-logos/{app_id}.svg` to the official brand logo
        is_legacy_placeholder = cur_key == f"app-logos/{app_id}.svg"
        if cur_key and not (bundled and is_legacy_placeholder):
            continue

        if bundled:
            raw_bytes, mime_type, ext = bundled
            object_key = f"{OFFICIAL_SEED_PREFIX}{app_id}.{ext}"
        else:
            c1, c2, label = DEFAULT_APP_SVG_SPECS.get(
                app_id,
                (app.get("brand_color") or "#10B981", "#0F172A", (app.get("name") or "AP")[:2].upper()),
            )
            raw_bytes = build_default_app_svg(c1, c2, label)
            mime_type = "image/svg+xml"
            object_key = f"app-logos/{app_id}.svg"

        try:
            await asyncio.to_thread(_upload_logo_sync, object_key, raw_bytes, mime_type)
            seeded[app_id] = object_key
        except Exception as exc:
            logger.warning("Failed to seed brand logo for %s into MinIO: %s", app_id, exc)
    return seeded
