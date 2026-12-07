import logging
import time
import uuid
from typing import Optional
import httpx
from app.attachments.repository import AttachmentRepository
from app.core.storage import upload_file_bytes, generate_presigned_url, delete_file_object
from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("attachment-service.service")

MIME_EXTENSION_MAP = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "application/pdf": "pdf",
}

DEFAULT_MAX_FILE_MB = 10
_max_size_cache: tuple[float, int] | None = None


def _detect_mime_from_magic_bytes(data: bytes) -> Optional[str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


class AttachmentService:
    @staticmethod
    async def get_max_attachment_size_mb() -> int:
        global _max_size_cache
        now = time.monotonic()
        if _max_size_cache is not None and (now - _max_size_cache[0]) < 4.0:
            return _max_size_cache[1]
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                resp = await client.get(
                    f"{settings.AUTH_SERVICE_URL}/api/auth/internal/settings",
                    headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                )
                if resp.status_code == 200:
                    mb = int(resp.json().get("data", {}).get("max_attachment_size_mb", DEFAULT_MAX_FILE_MB))
                    mb = max(1, min(20, mb))
                    _max_size_cache = (now, mb)
                    return mb
        except Exception:
            pass
        if _max_size_cache is not None:
            return _max_size_cache[1]
        return DEFAULT_MAX_FILE_MB

    @staticmethod
    async def upload_attachment(user_id: str, file_name: str, content_type: str, file_bytes: bytes) -> dict:
        file_size = len(file_bytes)
        if file_size == 0:
            raise AppError("EMPTY_FILE", "Tệp đính kèm rỗng (0 byte)", status_code=400)

        detected_mime = _detect_mime_from_magic_bytes(file_bytes)
        if detected_mime not in MIME_EXTENSION_MAP or (content_type and content_type not in MIME_EXTENSION_MAP):
            raise AppError("INVALID_FILE_TYPE", "Chỉ hỗ trợ tệp ảnh (JPEG, PNG) hoặc tài liệu PDF hợp lệ (BR-08)", status_code=400)

        max_mb = await AttachmentService.get_max_attachment_size_mb()
        if file_size > max_mb * 1024 * 1024:
            raise AppError("FILE_TOO_LARGE", f"Dung lượng tệp vượt quá giới hạn cho phép (tối đa {max_mb}MB)", status_code=400)

        safe_ext = MIME_EXTENSION_MAP[detected_mime]
        storage_key = f"{user_id}/{uuid.uuid4()}.{safe_ext}"
        safe_display_name = (file_name or f"receipt.{safe_ext}").replace("\\", "_").replace("/", "_")[:250]

        try:
            upload_file_bytes(file_bytes, storage_key, detected_mime)
        except Exception as e:
            raise AppError("STORAGE_ERROR", f"Không thể lưu trữ tệp tin lên MinIO: {str(e)}", status_code=500)

        record = await AttachmentRepository.create(
            user_id=user_id,
            file_name=safe_display_name,
            file_type=detected_mime,
            file_size=file_size,
            storage_key=storage_key,
        )

        record["presigned_url"] = generate_presigned_url(storage_key, expires_in=900)
        return record

    @staticmethod
    async def get_attachment_url(attachment_id: str, user_id: str) -> dict:
        record = await AttachmentRepository.get_by_id(attachment_id)
        if not record or record["user_id"] != user_id:
            raise AppError("NOT_FOUND", "Không tìm thấy tệp đính kèm hoặc không có quyền truy cập", status_code=404)

        url = generate_presigned_url(record["storage_key"], expires_in=900)
        record["presigned_url"] = url
        return record

    @staticmethod
    async def delete_attachment(attachment_id: str, user_id: str):
        record = await AttachmentRepository.get_by_id(attachment_id)
        if not record or record["user_id"] != user_id:
            raise AppError("NOT_FOUND", "Không tìm thấy tệp đính kèm hoặc không có quyền xóa", status_code=404)

        try:
            delete_file_object(record["storage_key"])
        except Exception as e:
            logger.warning(f"Failed deleting MinIO object {record['storage_key']}: {e}")

        await AttachmentRepository.delete(attachment_id)

    @staticmethod
    async def delete_attachment_internal(attachment_id: str, user_id: Optional[str] = None) -> bool:
        record = await AttachmentRepository.get_by_id(attachment_id)
        if not record:
            return False
        if user_id and record["user_id"] != user_id:
            return False
        try:
            delete_file_object(record["storage_key"])
        except Exception as e:
            logger.warning(f"Failed deleting MinIO object {record['storage_key']}: {e}")
        await AttachmentRepository.delete(attachment_id)
        return True

    @staticmethod
    async def purge_user_attachments(user_id: str) -> int:
        records = await AttachmentRepository.list_by_user(user_id)
        for rec in records:
            try:
                delete_file_object(rec["storage_key"])
            except Exception as e:
                logger.warning(f"Failed deleting MinIO object {rec['storage_key']} during user purge: {e}")
        return await AttachmentRepository.delete_by_user(user_id)
