import asyncio
import logging
from typing import Optional
import httpx
from fastapi import APIRouter, Depends, Query, Request
from app.categories.schemas import CategoryCreate, CategoryUpdate
from app.categories.service import CategoryService
from app.categories.repository import CategoryRepository
from app.core.cache import cache_delete_pattern
from app.core.config import settings
from app.core.security import get_current_user_claims, require_admin_claims, verify_internal_key
from app.core.errors import success, AppError

logger = logging.getLogger("category-service.routes")
router = APIRouter()

_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(4.0, connect=2.0),
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=15, keepalive_expiry=60.0),
        )
    return _http_client


async def close_http_client():
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


async def _emit_admin_audit(claims: dict, action: str, target_label: str, detail: str, request: Request):
    ip = request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or (request.client.host if request.client else "127.0.0.1")
    client = get_http_client()
    for attempt in range(2):
        try:
            r = await client.post(
                f"{settings.AUTH_SERVICE_URL}/api/auth/internal/audit-logs",
                json={
                    "admin_id": claims.get("sub"),
                    "admin_email": claims.get("email") or "admin",
                    "action": action,
                    "target_type": "CATEGORY",
                    "target_label": target_label,
                    "detail": detail,
                    "ip_address": ip[:50],
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=2.5,
            )
            if r.status_code == 200:
                return
        except Exception as e:
            if attempt == 1:
                logger.warning(f"Failed to emit admin audit log ({action}): {e}")
        if attempt == 0:
            await asyncio.sleep(0.25)

@router.get("")
async def get_categories(
    type: Optional[str] = Query(None, pattern="^(INCOME|EXPENSE)$"),
    format: Optional[str] = Query("tree", pattern="^(tree|flat)$"),
    include_archived: bool = Query(False),
    claims: dict = Depends(get_current_user_claims),
):
    if format == "flat":
        categories = await CategoryRepository.list_for_user(claims["sub"], type, include_archived=include_archived)
        for c in categories:
            c["is_system"] = c["user_id"] is None
        return success(data=categories)
    
    tree = await CategoryService.get_categories_tree(claims["sub"], type, include_archived=include_archived)
    return success(data=tree)

async def _fetch_finance_category_usage_map(strict: bool = False) -> dict:
    client = get_http_client()
    try:
        resp = await client.get(
            f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/categories/usage-map",
            headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
            timeout=3.5,
        )
        if resp.status_code == 200:
            return resp.json().get("data") or {}
    except Exception as e:
        logger.warning("Could not fetch finance category usage map: %s", e)
        if strict:
            raise AppError(
                "FINANCE_CHECK_UNAVAILABLE",
                "Không thể kiểm tra ràng buộc giao dịch/ngân sách tại finance-core-service",
                status_code=503,
            )
        return {}
    if strict:
        raise AppError(
            "FINANCE_CHECK_UNAVAILABLE",
            "Không thể kiểm tra ràng buộc giao dịch/ngân sách tại finance-core-service",
            status_code=503,
        )
    return {}

# --- Admin System Categories Endpoint (MUST be declared before /{category_id}) ---
@router.get("/admin/system")
async def admin_list_system_categories(
    include_archived: bool = Query(True),
    claims: dict = Depends(require_admin_claims),
):
    rows = await CategoryRepository.list_system_categories(include_archived=include_archived)
    override_map = await CategoryRepository.get_override_counts_map()
    finance_usage_map = await _fetch_finance_category_usage_map(strict=False)

    by_id = {}
    for row in rows:
        cid = row["category_id"]
        row["is_system"] = True
        row["children"] = []
        row["usage_count"] = int(finance_usage_map.get(cid, 0)) + int(override_map.get(cid, 0))
        by_id[cid] = row
    roots = []
    for row in rows:
        pid = row.get("parent_id")
        if pid and pid in by_id:
            by_id[pid]["children"].append(row)
        else:
            roots.append(row)
    for row in rows:
        row["can_permanent_delete"] = (row["usage_count"] == 0 and len(row["children"]) == 0)
    return success(data=roots)

@router.delete("/admin/{category_id}/permanent")
async def admin_permanent_delete_system_category(
    category_id: str,
    request: Request,
    claims: dict = Depends(require_admin_claims),
):
    finance_usage_map = await _fetch_finance_category_usage_map(strict=True)
    if int(finance_usage_map.get(category_id, 0)) > 0:
        raise AppError(
            "CATEGORY_IN_USE",
            "Danh mục này đã phát sinh giao dịch hoặc ngân sách tham chiếu. Vui lòng dùng chế độ Ẩn danh mục để bảo toàn lịch sử.",
            status_code=409,
        )
    outcome, cat_name = await CategoryRepository.hard_delete_system_category(category_id)
    if outcome == "NOT_FOUND":
        raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục hệ thống", status_code=404)
    if outcome == "HAS_CHILDREN":
        raise AppError("CATEGORY_HAS_CHILDREN", "Vui lòng xóa hoặc chuyển các danh mục con trước", status_code=409)
    if outcome == "HAS_OVERRIDES":
        raise AppError(
            "CATEGORY_IN_USE",
            "Danh mục này đã được người dùng tùy biến sử dụng, chỉ có thể Ẩn danh mục",
            status_code=409,
        )
    await cache_delete_pattern("categories:tree:*")
    await _emit_admin_audit(
        claims,
        "DELETE_CATEGORY",
        cat_name or category_id,
        "Xóa vĩnh viễn danh mục mặc định chưa phát sinh dữ liệu",
        request,
    )
    return success(message="Đã xóa vĩnh viễn danh mục mặc định")

# --- Internal Inter-Service Endpoints (MUST be declared before /{category_id}) ---
@router.get("/internal/for-user/{user_id}", dependencies=[Depends(verify_internal_key)])
async def list_categories_for_user_internal(user_id: str):
    categories = await CategoryRepository.list_for_user(user_id, include_archived=True)
    for c in categories:
        c["is_system"] = c["user_id"] is None
    return success(data=categories)
@router.get("/internal/stats", dependencies=[Depends(verify_internal_key)])
async def get_category_stats_internal():
    stats = await CategoryRepository.get_system_stats()
    return success(data=stats)

@router.delete("/internal/users/{user_id}", dependencies=[Depends(verify_internal_key)])
async def purge_user_categories_internal(user_id: str):
    purged = await CategoryRepository.purge_user_data(user_id)
    await cache_delete_pattern(f"categories:tree:{user_id}:*")
    return success(data=purged, message="Đã xóa danh mục cá nhân của người dùng")

@router.get("/internal/all/list", dependencies=[Depends(verify_internal_key)])
async def list_all_categories_internal():
    categories = await CategoryRepository.list_all_flat()
    for c in categories:
        c["is_system"] = c["user_id"] is None
    return success(data=categories)

@router.get("/internal/{category_id}", dependencies=[Depends(verify_internal_key)])
async def get_category_internal(category_id: str):
    category = await CategoryRepository.get_by_id(category_id)
    if not category:
        raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)
    category["is_system"] = category["user_id"] is None
    return success(data=category)

@router.get("/{category_id}")
async def get_category_by_id(category_id: str, claims: dict = Depends(get_current_user_claims)):
    category = await CategoryRepository.get_by_id(category_id, claims["sub"])
    if not category:
        raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)
    if category["user_id"] is not None and category["user_id"] != claims["sub"]:
        raise AppError("FORBIDDEN", "Không có quyền xem danh mục cá nhân của người dùng khác", status_code=403)
    category["is_system"] = category["user_id"] is None
    return success(data=category)

@router.post("")
async def create_category(
    payload: CategoryCreate,
    request: Request,
    claims: dict = Depends(get_current_user_claims),
):
    role = claims.get("role", "USER")
    created = await CategoryService.create_category(
        user_id=claims["sub"],
        user_role=role,
        payload=payload.model_dump(),
    )
    if role == "ADMIN" and created.get("is_system"):
        await cache_delete_pattern("categories:tree:*")
    await _emit_admin_audit(claims, "CREATE_CATEGORY", created["name"], f"Thêm danh mục mặc định ({created['type']})", request)
    return success(data=created, message="Tạo danh mục mới thành công")

@router.put("/{category_id}")
async def update_category(
    category_id: str,
    payload: CategoryUpdate,
    request: Request,
    claims: dict = Depends(get_current_user_claims),
):
    role = claims.get("role", "USER")
    updated = await CategoryService.update_category(
        category_id=category_id,
        user_id=claims["sub"],
        user_role=role,
        payload=payload.model_dump(exclude_unset=True),
    )
    if role == "ADMIN" and updated.get("is_system"):
        await cache_delete_pattern("categories:tree:*")
    await _emit_admin_audit(claims, "UPDATE_CATEGORY", updated["name"], "Cập nhật danh mục mặc định", request)
    return success(data=updated, message="Cập nhật danh mục thành công")

@router.delete("/{category_id}")
async def delete_category(
    category_id: str,
    request: Request,
    claims: dict = Depends(get_current_user_claims),
):
    role = claims.get("role", "USER")
    existing = await CategoryRepository.get_by_id(category_id) if role == "ADMIN" else None
    await CategoryService.delete_category(
        category_id=category_id,
        user_id=claims["sub"],
        user_role=role,
    )
    if role == "ADMIN" and existing and existing.get("user_id") is None:
        await cache_delete_pattern("categories:tree:*")
    await _emit_admin_audit(claims, "ARCHIVE_CATEGORY", existing["name"], "Ẩn danh mục mặc định", request)
    return success(message="Lưu trữ ẩn danh mục thành công (Soft Delete)")

@router.post("/{category_id}/restore")
async def restore_category(
    category_id: str,
    request: Request,
    claims: dict = Depends(get_current_user_claims),
):
    role = claims.get("role", "USER")
    existing = await CategoryRepository.get_by_id(category_id) if role == "ADMIN" else None
    await CategoryService.restore_category(
        category_id=category_id,
        user_id=claims["sub"],
        user_role=role,
    )
    if role == "ADMIN" and existing and existing.get("user_id") is None:
        await cache_delete_pattern("categories:tree:*")
    await _emit_admin_audit(claims, "RESTORE_CATEGORY", existing["name"], "Khôi phục danh mục mặc định", request)
    return success(message="Khôi phục danh mục thành công")
