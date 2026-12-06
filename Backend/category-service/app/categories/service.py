from typing import List, Dict, Any, Optional
from app.categories.repository import CategoryRepository
from app.core.cache import cache_get_json, cache_set_json, cache_delete_pattern
from app.core.errors import AppError

class CategoryService:
    @staticmethod
    async def get_categories_tree(user_id: str, category_type: Optional[str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
        cache_key = f"categories:tree:{user_id}:{category_type or 'all'}:{int(include_archived)}"
        cached = await cache_get_json(cache_key)
        if cached is not None:
            return cached

        rows = await CategoryRepository.list_for_user(user_id, category_type, include_archived=include_archived)
        
        # Build tree structure
        by_id = {}
        for row in rows:
            row["is_system"] = row["user_id"] is None
            row["children"] = []
            by_id[row["category_id"]] = row
            
        root_nodes = []
        for row in rows:
            parent_id = row.get("parent_id")
            if parent_id and parent_id in by_id:
                by_id[parent_id]["children"].append(row)
            else:
                root_nodes.append(row)
                
        await cache_set_json(cache_key, root_nodes, ttl_seconds=300)
        return root_nodes

    @staticmethod
    async def create_category(user_id: str, user_role: str, payload: dict) -> dict:
        parent_id = payload.get("parent_id")
        if parent_id:
            parent = await CategoryRepository.get_by_id(parent_id, user_id)
            if not parent:
                raise AppError("PARENT_NOT_FOUND", "Danh mục cha không tồn tại", status_code=404)
            if parent.get("type") != payload["type"]:
                raise AppError("TYPE_MISMATCH", "Loại danh mục con phải trùng khớp với danh mục cha", status_code=400)

        # Only ADMIN can create global system categories (user_id = None)
        target_user_id = None if (user_role == "ADMIN" and payload.get("is_system")) else user_id
        
        category = await CategoryRepository.create(
            user_id=target_user_id,
            name=payload["name"],
            category_type=payload["type"],
            icon=payload.get("icon") or "folder",
            color=payload.get("color") or "#3B82F6",
            parent_id=parent_id,
        )
        category["is_system"] = category["user_id"] is None
        return category

    @staticmethod
    async def update_category(category_id: str, user_id: str, user_role: str, payload: dict) -> dict:
        category = await CategoryRepository.get_by_id(category_id, user_id)
        if not category:
            raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)
        
        # If user is editing someone else's private category
        if category["user_id"] is not None and category["user_id"] != user_id and user_role != "ADMIN":
            raise AppError("FORBIDDEN", "Không có quyền chỉnh sửa danh mục của người dùng khác", status_code=403)

        # If system category and not admin -> Save personal user override
        if category["user_id"] is None and user_role != "ADMIN":
            await CategoryRepository.upsert_user_override(
                user_id=user_id,
                category_id=category_id,
                name=payload.get("name"),
                icon=payload.get("icon"),
                color=payload.get("color"),
            )
            updated = await CategoryRepository.get_by_id(category_id, user_id)
            updated["is_system"] = True
            return updated

        # Otherwise update category record directly (user's private category or admin updating system category)
        updated = await CategoryRepository.update(
            category_id=category_id,
            name=payload.get("name"),
            icon=payload.get("icon"),
            color=payload.get("color"),
            parent_id=payload.get("parent_id"),
        )
        updated["is_system"] = updated["user_id"] is None
        return updated

    @staticmethod
    async def delete_category(category_id: str, user_id: str, user_role: str):
        category = await CategoryRepository.get_by_id(category_id, user_id)
        if not category:
            raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)
        
        if category["user_id"] is not None and category["user_id"] != user_id and user_role != "ADMIN":
            raise AppError("FORBIDDEN", "Không có quyền xóa danh mục của người dùng khác", status_code=403)

        # If system category and not admin -> Archive only for this user
        if category["user_id"] is None and user_role != "ADMIN":
            await CategoryRepository.upsert_user_override(
                user_id=user_id,
                category_id=category_id,
                is_archived=True,
            )
            return

        # Soft delete (archive) original category
        await CategoryRepository.soft_delete(category_id)

    @staticmethod
    async def restore_category(category_id: str, user_id: str, user_role: str):
        category = await CategoryRepository.get_by_id(category_id, user_id)
        if not category:
            raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)
        
        if category["user_id"] is not None and category["user_id"] != user_id and user_role != "ADMIN":
            raise AppError("FORBIDDEN", "Không có quyền khôi phục danh mục của người dùng khác", status_code=403)

        # If system category and not admin -> Un-archive for this user
        if category["user_id"] is None and user_role != "ADMIN":
            await CategoryRepository.upsert_user_override(
                user_id=user_id,
                category_id=category_id,
                is_archived=False,
            )
            return

        await CategoryRepository.restore(category_id)
