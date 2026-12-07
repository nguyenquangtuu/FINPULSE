import uuid
from typing import Optional, List, Dict, Any
import aiomysql
from app.core.database import db_pool

class CategoryRepository:
    @staticmethod
    async def get_by_id(category_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if user_id:
                    sql = """
                    SELECT 
                        c.category_id,
                        c.user_id,
                        COALESCE(uco.name, c.name) AS name,
                        c.type,
                        COALESCE(uco.icon, c.icon) AS icon,
                        COALESCE(uco.color, c.color) AS color,
                        c.parent_id,
                        CASE 
                            WHEN c.user_id IS NULL THEN (c.is_archived OR COALESCE(uco.is_archived, FALSE))
                            ELSE c.is_archived 
                        END AS is_archived,
                        c.created_at,
                        c.updated_at
                    FROM categories c
                    LEFT JOIN user_category_overrides uco 
                        ON c.category_id = uco.category_id AND uco.user_id = %s
                    WHERE c.category_id = %s
                    """
                    await cur.execute(sql, (user_id, category_id))
                else:
                    await cur.execute("SELECT * FROM categories WHERE category_id = %s", (category_id,))
                return await cur.fetchone()

    @staticmethod
    async def list_for_user(user_id: str, category_type: Optional[str] = None, include_archived: bool = False) -> List[Dict[str, Any]]:
        sql = """
        SELECT 
            c.category_id,
            c.user_id,
            COALESCE(uco.name, c.name) AS name,
            c.type,
            COALESCE(uco.icon, c.icon) AS icon,
            COALESCE(uco.color, c.color) AS color,
            c.parent_id,
            CASE 
                WHEN c.user_id IS NULL THEN (c.is_archived OR COALESCE(uco.is_archived, FALSE))
                ELSE c.is_archived 
            END AS is_archived,
            c.created_at,
            c.updated_at
        FROM categories c
        LEFT JOIN user_category_overrides uco 
            ON c.category_id = uco.category_id AND uco.user_id = %s
        WHERE (c.user_id IS NULL OR c.user_id = %s)
        """
        params = [user_id, user_id]
        
        if not include_archived:
            sql += """
            AND c.is_archived = FALSE
            AND COALESCE(uco.is_archived, FALSE) = FALSE
            """
        if category_type:
            sql += " AND c.type = %s"
            params.append(category_type)
            
        sql += " ORDER BY c.parent_id ASC, name ASC"
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(sql, tuple(params))
                return await cur.fetchall()

    @staticmethod
    async def list_all_flat() -> List[Dict[str, Any]]:
        sql = "SELECT * FROM categories ORDER BY parent_id ASC, name ASC"
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(sql)
                return await cur.fetchall()

    @staticmethod
    async def create(user_id: Optional[str], name: str, category_type: str, icon: str, color: str, parent_id: Optional[str]) -> Dict[str, Any]:
        category_id = str(uuid.uuid4())
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO categories (category_id, user_id, name, type, icon, color, parent_id, is_archived)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE)
                    """,
                    (category_id, user_id, name, category_type, icon, color, parent_id),
                )
        return await CategoryRepository.get_by_id(category_id, user_id)

    @staticmethod
    async def update(category_id: str, name: Optional[str], icon: Optional[str], color: Optional[str], parent_id: Optional[str] = "__UNSET__") -> Dict[str, Any]:
        updates = []
        params = []
        if name is not None:
            updates.append("name = %s")
            params.append(name)
        if icon is not None:
            updates.append("icon = %s")
            params.append(icon)
        if color is not None:
            updates.append("color = %s")
            params.append(color)
        if parent_id != "__UNSET__":
            updates.append("parent_id = %s")
            params.append(parent_id if parent_id else None)
            
        if not updates:
            return await CategoryRepository.get_by_id(category_id)
            
        params.append(category_id)
        sql = f"UPDATE categories SET {', '.join(updates)} WHERE category_id = %s"
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(sql, tuple(params))
        return await CategoryRepository.get_by_id(category_id)

    @staticmethod
    async def upsert_user_override(
        user_id: str,
        category_id: str,
        name: Optional[str] = None,
        icon: Optional[str] = None,
        color: Optional[str] = None,
        is_archived: Optional[bool] = None,
    ):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO user_category_overrides (user_id, category_id, name, icon, color, is_archived)
                    VALUES (%s, %s, %s, %s, %s, COALESCE(%s, FALSE))
                    ON DUPLICATE KEY UPDATE
                        name = COALESCE(%s, name),
                        icon = COALESCE(%s, icon),
                        color = COALESCE(%s, color),
                        is_archived = COALESCE(%s, is_archived)
                    """,
                    (user_id, category_id, name, icon, color, is_archived, name, icon, color, is_archived),
                )

    @staticmethod
    async def has_children(category_id: str) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1 FROM categories WHERE parent_id = %s LIMIT 1", (category_id,))
                return (await cur.fetchone()) is not None

    @staticmethod
    async def list_child_ids(category_id: str, user_id: Optional[str] = None) -> List[str]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if user_id:
                    await cur.execute(
                        "SELECT category_id FROM categories WHERE parent_id = %s AND (user_id IS NULL OR user_id = %s)",
                        (category_id, user_id),
                    )
                else:
                    await cur.execute("SELECT category_id FROM categories WHERE parent_id = %s", (category_id,))
                return [r["category_id"] for r in await cur.fetchall()]

    @staticmethod
    async def soft_delete(category_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("UPDATE categories SET is_archived = TRUE WHERE category_id = %s", (category_id,))

    @staticmethod
    async def soft_delete_cascade(category_id: str):
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE categories SET is_archived = TRUE WHERE category_id = %s OR parent_id = %s",
                        (category_id, category_id),
                    )
                await conn.commit()
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def restore(category_id: str):
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute("UPDATE categories SET is_archived = FALSE WHERE category_id = %s", (category_id,))

    @staticmethod
    async def list_system_categories(include_archived: bool = True) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM categories WHERE user_id IS NULL"
        if not include_archived:
            sql += " AND is_archived = FALSE"
        sql += " ORDER BY parent_id ASC, name ASC"
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(sql)
                return await cur.fetchall()

    @staticmethod
    async def get_override_counts_map() -> Dict[str, int]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    "SELECT category_id, COUNT(*) AS cnt FROM user_category_overrides GROUP BY category_id"
                )
                rows = await cur.fetchall()
                return {r["category_id"]: int(r["cnt"]) for r in rows}

    @staticmethod
    async def hard_delete_system_category(category_id: str) -> tuple[str, Optional[str]]:
        """
        Atomically delete a system category ONLY if it has 0 child categories and 0 user overrides.
        Returns (status_code, category_name).
        """
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        "SELECT * FROM categories WHERE category_id = %s AND user_id IS NULL FOR UPDATE",
                        (category_id,),
                    )
                    target = await cur.fetchone()
                    if not target:
                        await conn.rollback()
                        return "NOT_FOUND", None

                    await cur.execute("SELECT COUNT(*) AS cnt FROM categories WHERE parent_id = %s", (category_id,))
                    child_cnt = int((await cur.fetchone() or {}).get("cnt", 0))
                    if child_cnt > 0:
                        await conn.rollback()
                        return "HAS_CHILDREN", target["name"]

                    await cur.execute(
                        "SELECT COUNT(*) AS cnt FROM user_category_overrides WHERE category_id = %s",
                        (category_id,),
                    )
                    ov_cnt = int((await cur.fetchone() or {}).get("cnt", 0))
                    if ov_cnt > 0:
                        await conn.rollback()
                        return "HAS_OVERRIDES", target["name"]

                    await cur.execute("DELETE FROM categories WHERE category_id = %s AND user_id IS NULL", (category_id,))
                await conn.commit()
                return "DELETED", target["name"]
            except Exception as e:
                await conn.rollback()
                raise e

    @staticmethod
    async def get_system_stats() -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT
                        COUNT(*) AS total_system_categories,
                        COALESCE(SUM(CASE WHEN type = 'EXPENSE' AND is_archived = FALSE THEN 1 ELSE 0 END), 0) AS active_expense_categories,
                        COALESCE(SUM(CASE WHEN type = 'INCOME' AND is_archived = FALSE THEN 1 ELSE 0 END), 0) AS active_income_categories,
                        COALESCE(SUM(CASE WHEN is_archived = TRUE THEN 1 ELSE 0 END), 0) AS archived_system_categories
                    FROM categories
                    WHERE user_id IS NULL
                    """
                )
                row = await cur.fetchone() or {}
                return {
                    "total_system_categories": int(row.get("total_system_categories", 0)),
                    "active_expense_categories": int(row.get("active_expense_categories", 0)),
                    "active_income_categories": int(row.get("active_income_categories", 0)),
                    "archived_system_categories": int(row.get("archived_system_categories", 0)),
                }

    @staticmethod
    async def purge_user_data(user_id: str) -> Dict[str, int]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    await cur.execute("DELETE FROM user_category_overrides WHERE user_id = %s", (user_id,))
                    ov_deleted = cur.rowcount
                    # Clear parent_id first on personal subcategories to avoid self-FK ordering issues
                    await cur.execute("UPDATE categories SET parent_id = NULL WHERE user_id = %s", (user_id,))
                    await cur.execute("DELETE FROM categories WHERE user_id = %s", (user_id,))
                    cat_deleted = cur.rowcount
                await conn.commit()
                return {"overrides": ov_deleted, "categories": cat_deleted}
            except Exception as e:
                await conn.rollback()
                raise e
