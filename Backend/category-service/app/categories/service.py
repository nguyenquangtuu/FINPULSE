from typing import List, Dict, Any, Optional
from app.categories.repository import CategoryRepository
from app.core.errors import AppError


class CategoryService:
    @staticmethod
    async def _assert_valid_parent(
        category_id: Optional[str],
        parent_id: Optional[str],
        expected_type: str,
        user_id: str,
        is_system_target: bool,
    ):
        if not parent_id:
            return
        if category_id and parent_id == category_id:
            raise AppError("INVALID_PARENT", "Danh mục không thể tự làm danh mục cha của chính nó", status_code=400)

        parent = await CategoryRepository.get_by_id(parent_id)
        if not parent:
            raise AppError("PARENT_NOT_FOUND", "Danh mục cha không tồn tại", status_code=404)
        if parent.get("user_id") is not None:
            if is_system_target:
                raise AppError("INVALID_PARENT", "Danh mục hệ thống không thể thuộc danh mục cá nhân", status_code=400)
            if parent["user_id"] != user_id:
                raise AppError("FORBIDDEN", "Không thể chọn danh mục cha của người dùng khác", status_code=403)
        if parent.get("type") != expected_type:
            raise AppError("TYPE_MISMATCH", "Loại danh mục con phải trùng khớp với danh mục cha", status_code=400)

        # Cycle & max-depth check: walk ancestors
        visited = {category_id} if category_id else set()
        cur_pid = parent_id
        depth = 0
        while cur_pid:
            if cur_pid in visited:
                raise AppError("CATEGORY_CYCLE", "Phát hiện vòng lặp phân cấp danh mục Cha - Con", status_code=400)
            visited.add(cur_pid)
            depth += 1
            if depth > 5:
                raise AppError("MAX_DEPTH_EXCEEDED", "Cây danh mục vượt quá độ sâu phân cấp tối đa", status_code=400)
            anc = await CategoryRepository.get_by_id(cur_pid)
            cur_pid = anc.get("parent_id") if anc else None

    @staticmethod
    async def get_categories_tree(user_id: str, category_type: Optional[str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
        rows = await CategoryRepository.list_for_user(user_id, category_type, include_archived=include_archived)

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

        return root_nodes

    @staticmethod
    async def create_category(user_id: str, user_role: str, payload: dict) -> dict:
        target_user_id = None if (user_role == "ADMIN" and payload.get("is_system")) else user_id
        parent_id = payload.get("parent_id") or None
        await CategoryService._assert_valid_parent(
            category_id=None,
            parent_id=parent_id,
            expected_type=payload["type"],
            user_id=user_id,
            is_system_target=(target_user_id is None),
        )

        category = await CategoryRepository.create(
            user_id=target_user_id,
            name=payload["name"].strip(),
            category_type=payload["type"],
            icon=payload.get("icon") or "folder",
            color=payload.get("color") or "#3B82F6",
            parent_id=parent_id,
        )
        category["is_system"] = category["user_id"] is None
        return category

    @staticmethod
    async def update_category(category_id: str, user_id: str, user_role: str, payload: dict) -> dict:
        raw_cat = await CategoryRepository.get_by_id(category_id)
        if not raw_cat:
            raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)

        # Strict isolation (BR-09, NFR-06): private user categories belong strictly to their owner (even Admin cannot alter private user data)
        if raw_cat["user_id"] is not None and raw_cat["user_id"] != user_id:
            raise AppError("FORBIDDEN", "Không có quyền chỉnh sửa danh mục cá nhân của người dùng khác", status_code=403)

        # If system category and regular user -> Save personal user override
        if raw_cat["user_id"] is None and user_role != "ADMIN":
            await CategoryRepository.upsert_user_override(
                user_id=user_id,
                category_id=category_id,
                name=payload.get("name").strip() if payload.get("name") else None,
                icon=payload.get("icon"),
                color=payload.get("color"),
            )
            updated = await CategoryRepository.get_by_id(category_id, user_id)
            updated["is_system"] = True
            return updated

        if "parent_id" in payload:
            new_pid = payload.get("parent_id") or None
            await CategoryService._assert_valid_parent(
                category_id=category_id,
                parent_id=new_pid,
                expected_type=raw_cat["type"],
                user_id=user_id,
                is_system_target=(raw_cat["user_id"] is None),
            )

        updated = await CategoryRepository.update(
            category_id=category_id,
            name=payload.get("name").strip() if payload.get("name") else None,
            icon=payload.get("icon"),
            color=payload.get("color"),
            parent_id=payload["parent_id"] if "parent_id" in payload else "__UNSET__",
        )
        updated["is_system"] = updated["user_id"] is None
        return updated

    @staticmethod
    async def delete_category(category_id: str, user_id: str, user_role: str):
        raw_cat = await CategoryRepository.get_by_id(category_id)
        if not raw_cat:
            raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)

        if raw_cat["user_id"] is not None and raw_cat["user_id"] != user_id:
            raise AppError("FORBIDDEN", "Không có quyền xóa danh mục cá nhân của người dùng khác", status_code=403)

        if raw_cat["user_id"] is None and user_role != "ADMIN":
            await CategoryRepository.upsert_user_override(
                user_id=user_id,
                category_id=category_id,
                is_archived=True,
            )
            return

        await CategoryRepository.soft_delete(category_id)

    @staticmethod
    async def restore_category(category_id: str, user_id: str, user_role: str):
        raw_cat = await CategoryRepository.get_by_id(category_id)
        if not raw_cat:
            raise AppError("CATEGORY_NOT_FOUND", "Không tìm thấy danh mục", status_code=404)

        if raw_cat["user_id"] is not None and raw_cat["user_id"] != user_id:
            raise AppError("FORBIDDEN", "Không có quyền khôi phục danh mục cá nhân của người dùng khác", status_code=403)

        if raw_cat["user_id"] is None and user_role != "ADMIN":
            await CategoryRepository.upsert_user_override(
                user_id=user_id,
                category_id=category_id,
                is_archived=False,
            )
            return

        await CategoryRepository.restore(category_id)
