from typing import Optional
from urllib.parse import quote
from fastapi import APIRouter, Depends, Query, Response, UploadFile, File
from pydantic import BaseModel
from app.attachments.service import AttachmentService, HARD_CAP_FILE_MB, build_signed_view_url
from app.core.security import get_current_user_claims, verify_internal_key
from app.core.errors import AppError, success

router = APIRouter()


class LinkTransactionPayload(BaseModel):
    transaction_id: str
    user_id: Optional[str] = None


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    buf = bytearray()
    chunk_size = 64 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise AppError(
                "FILE_TOO_LARGE",
                f"Dung lượng tệp vượt quá giới hạn tối đa của hệ thống ({HARD_CAP_FILE_MB}MB)",
                status_code=400,
            )
    return bytes(buf)


@router.post("/upload")
async def upload_attachment(
    file: UploadFile = File(...),
    claims: dict = Depends(get_current_user_claims),
):
    max_mb = await AttachmentService.get_max_attachment_size_mb()
    contents = await _read_bounded_upload(file, max_bytes=max_mb * 1024 * 1024)
    result = await AttachmentService.upload_attachment(
        user_id=claims["sub"],
        file_name=file.filename or "receipt.jpg",
        content_type=file.content_type or "image/jpeg",
        file_bytes=contents,
    )
    return success(data=result, message="Tải lên tệp chứng từ thành công")


@router.get("/{attachment_id}/url")
async def get_attachment_url(
    attachment_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    result = await AttachmentService.get_attachment_url(attachment_id, claims["sub"])
    return success(data=result)


@router.get("/{attachment_id}/view")
async def stream_signed_attachment_view(
    attachment_id: str,
    exp: int = Query(...),
    sig: str = Query(...),
):
    raw_bytes, mime_type, file_name = await AttachmentService.read_signed_attachment_content(
        attachment_id=attachment_id, exp=exp, sig=sig
    )
    encoded_name = quote(file_name or "receipt")
    return Response(
        content=raw_bytes,
        media_type=mime_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}",
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{attachment_id}")
async def delete_attachment(
    attachment_id: str,
    claims: dict = Depends(get_current_user_claims),
):
    await AttachmentService.delete_attachment(attachment_id, claims["sub"])
    return success(message="Xóa tệp chứng từ thành công")


# Internal endpoints for finance-core-service, cron-worker & api-gateway
@router.get("/internal/stats", dependencies=[Depends(verify_internal_key)])
async def get_attachment_stats_internal():
    from app.attachments.repository import AttachmentRepository
    stats = await AttachmentRepository.get_storage_stats()
    return success(data=stats)


@router.post("/internal/cleanup-orphans", dependencies=[Depends(verify_internal_key)])
async def cleanup_orphan_attachments_internal():
    removed = await AttachmentService.cleanup_orphan_attachments(older_than_hours=24)
    return success(data={"orphan_files_deleted": removed}, message="Đã dọn dẹp chứng từ mồ côi")


@router.delete("/internal/users/{user_id}", dependencies=[Depends(verify_internal_key)])
async def purge_user_attachments_internal(user_id: str):
    purged_count = await AttachmentService.purge_user_attachments(user_id)
    return success(data={"deleted_files": purged_count}, message="Đã xóa toàn bộ tệp chứng từ của người dùng")


@router.post("/internal/{attachment_id}/link", dependencies=[Depends(verify_internal_key)])
async def link_attachment_transaction_internal(attachment_id: str, payload: LinkTransactionPayload):
    from app.attachments.repository import AttachmentRepository
    linked = await AttachmentRepository.link_transaction(
        attachment_id=attachment_id,
        transaction_id=payload.transaction_id,
        user_id=payload.user_id,
    )
    return success(data={"linked": linked})


@router.get("/internal/{attachment_id}", dependencies=[Depends(verify_internal_key)])
async def get_attachment_internal(attachment_id: str):
    from app.attachments.repository import AttachmentRepository

    rec = await AttachmentRepository.get_by_id(attachment_id)
    if not rec:
        raise AppError("NOT_FOUND", "Không tìm thấy tệp đính kèm", status_code=404)
    rec["presigned_url"] = build_signed_view_url(attachment_id, expires_in=900)
    return success(data=rec)


@router.delete("/internal/{attachment_id}", dependencies=[Depends(verify_internal_key)])
async def delete_attachment_internal(
    attachment_id: str,
    user_id: Optional[str] = Query(None),
):
    deleted = await AttachmentService.delete_attachment_internal(attachment_id, user_id)
    return success(data={"deleted": deleted}, message="Đã dọn tệp chứng từ nội bộ")
