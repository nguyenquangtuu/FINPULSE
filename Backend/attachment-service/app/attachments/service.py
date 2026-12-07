import time
import uuid
from typing import Optional
import httpx
from app.attachments.repository import AttachmentRepository
from app.core.storage import upload_file_bytes, generate_presigned_url, delete_file_object
from app.core.config import settings
from app.core.errors import AppError

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "application/pdf",
}

DEFAULT_MAX_FILE_MB = 10
_max_size_cache: tuple[float, int] | None = None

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
        return DEFAULT_MAX_FILE_MB

    @staticmethod
    async def upload_attachment(user_id: str, file_name: str, content_type: str, file_bytes: bytes) -> dict:
        if content_type not in ALLOWED_MIME_TYPES:
            raise AppError("INVALID_FILE_TYPE", "Chỉ hỗ trợ tệp ảnh (JPEG, PNG) hoặc tài liệu PDF (BR-08)", status_code=400)
        
        file_size = len(file_bytes)
        if file_size == 0:
            raise AppError("EMPTY_FILE", "Tệp đính kèm rỗng (0 byte)", status_code=400)
        max_mb = await AttachmentService.get_max_attachment_size_mb()
        if file_size > max_mb * 1024 * 1024:
            raise AppError("FILE_TOO_LARGE", f"Dung lượng tệp vượt quá giới hạn cho phép (tối đa {max_mb}MB)", status_code=400)

        # Generate storage key
        file_ext = file_name.split(".")[-1] if "." in file_name else "bin"
        storage_key = f"{user_id}/{uuid.uuid4()}.{file_ext}"

        # Upload to MinIO
        try:
            upload_file_bytes(file_bytes, storage_key, content_type)
        except Exception as e:
            raise AppError("STORAGE_ERROR", f"Không thể lưu trữ tệp tin lên MinIO: {str(e)}", status_code=500)

        # Save metadata
        record = await AttachmentRepository.create(
            user_id=user_id,
            file_name=file_name,
            file_type=content_type,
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
        except Exception:
            pass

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
        except Exception:
            pass
        await AttachmentRepository.delete(attachment_id)
        return True

    @staticmethod
    async def purge_user_attachments(user_id: str) -> int:
        records = await AttachmentRepository.list_by_user(user_id)
        for rec in records:
            try:
                delete_file_object(rec["storage_key"])
            except Exception:
                pass
        return await AttachmentRepository.delete_by_user(user_id)
