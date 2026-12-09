import json
from typing import Any, Dict, List, Optional
import aiomysql
from app.core.database import db_pool


def _parse_json(val: Any, fallback: Any):
    if val is None:
        return fallback
    if isinstance(val, (dict, list)):
        return val
    if isinstance(val, (bytes, bytearray)):
        val = val.decode("utf-8", errors="ignore")
    if isinstance(val, str):
        try:
            return json.loads(val)
        except Exception:
            return fallback
    return fallback


def _hydrate_app_row(row: Dict[str, Any], providers: Optional[List[str]] = None) -> Dict[str, Any]:
    out = dict(row)
    out["supports_all_providers"] = bool(out.get("supports_all_providers"))
    out["creates_wallet"] = bool(out.get("creates_wallet"))
    out["is_enabled"] = bool(out.get("is_enabled"))
    out["field_definitions"] = _parse_json(out.get("field_definitions"), {"link_fields": [], "secret_fields": []})
    out["public_config"] = _parse_json(out.get("public_config"), {})
    out["provider_codes"] = providers if providers is not None else []
    if out.get("created_at"):
        out["created_at"] = out["created_at"].isoformat() if hasattr(out["created_at"], "isoformat") else str(out["created_at"])
    if out.get("updated_at"):
        out["updated_at"] = out["updated_at"].isoformat() if hasattr(out["updated_at"], "isoformat") else str(out["updated_at"])
    return out


def _hydrate_connection_row(row: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(row)
    out["metadata"] = _parse_json(out.get("metadata"), {})
    if out.get("created_at"):
        out["created_at"] = out["created_at"].isoformat() if hasattr(out["created_at"], "isoformat") else str(out["created_at"])
    if out.get("updated_at"):
        out["updated_at"] = out["updated_at"].isoformat() if hasattr(out["updated_at"], "isoformat") else str(out["updated_at"])
    return out


class IntegrationRepository:
    @staticmethod
    async def list_apps(include_disabled: bool = False) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                where_sql = "" if include_disabled else "WHERE a.is_enabled = TRUE"
                await cur.execute(
                    f"""
                    SELECT a.*,
                           (SELECT COUNT(*) FROM integration_connections c WHERE c.app_id = a.app_id) AS total_connections
                    FROM integration_apps a
                    {where_sql}
                    ORDER BY a.display_order ASC, a.name ASC
                    """
                )
                rows = await cur.fetchall()
                if not rows:
                    return []

                app_ids = [r["app_id"] for r in rows]
                placeholders = ",".join(["%s"] * len(app_ids))
                await cur.execute(
                    f"""
                    SELECT app_id, provider_code
                    FROM integration_app_providers
                    WHERE app_id IN ({placeholders})
                    ORDER BY provider_code ASC
                    """,
                    app_ids,
                )
                prov_rows = await cur.fetchall()
                prov_map: Dict[str, List[str]] = {aid: [] for aid in app_ids}
                for pr in prov_rows:
                    prov_map[pr["app_id"]].append(pr["provider_code"])

                return [_hydrate_app_row(r, prov_map.get(r["app_id"], [])) for r in rows]

    @staticmethod
    async def get_app(app_id: str) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT a.*,
                           (SELECT COUNT(*) FROM integration_connections c WHERE c.app_id = a.app_id) AS total_connections
                    FROM integration_apps a
                    WHERE a.app_id = %s
                    """,
                    (app_id,),
                )
                row = await cur.fetchone()
                if not row:
                    return None
                await cur.execute(
                    "SELECT provider_code FROM integration_app_providers WHERE app_id = %s ORDER BY provider_code ASC",
                    (app_id,),
                )
                prov_rows = await cur.fetchall()
                return _hydrate_app_row(row, [p["provider_code"] for p in prov_rows])

    @staticmethod
    async def create_app(data: Dict[str, Any], provider_codes: List[str]) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    await cur.execute(
                        """
                        INSERT INTO integration_apps (
                            app_id, name, vendor, app_group, driver_key, description, badge_text,
                            brand_color, logo_object_key, supports_all_providers, creates_wallet,
                            identifier_mask_mode, field_definitions, public_config, encrypted_secrets,
                            is_enabled, display_order
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            data["app_id"],
                            data["name"],
                            data["vendor"],
                            data["app_group"],
                            data["driver_key"],
                            data.get("description"),
                            data.get("badge_text"),
                            data.get("brand_color", "#10B981"),
                            data.get("logo_object_key"),
                            bool(data.get("supports_all_providers", False)),
                            bool(data.get("creates_wallet", True)),
                            data.get("identifier_mask_mode", "LAST4"),
                            json.dumps(data["field_definitions"], ensure_ascii=False),
                            json.dumps(data.get("public_config") or {}, ensure_ascii=False),
                            data.get("encrypted_secrets"),
                            bool(data.get("is_enabled", True)),
                            int(data.get("display_order", 100)),
                        ),
                    )
                    clean_codes = sorted({c.strip().upper() for c in provider_codes if c and c.strip()})
                    for code in clean_codes:
                        await cur.execute(
                            "INSERT INTO integration_app_providers (app_id, provider_code) VALUES (%s, %s)",
                            (data["app_id"], code),
                        )
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        created = await IntegrationRepository.get_app(data["app_id"])
        assert created is not None
        return created

    @staticmethod
    async def update_app(
        app_id: str,
        updates: Dict[str, Any],
        provider_codes: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor(aiomysql.DictCursor) as cur:
                    if updates:
                        cols = []
                        vals = []
                        for k, v in updates.items():
                            cols.append(f"{k} = %s")
                            if k in ("field_definitions", "public_config") and v is not None:
                                vals.append(json.dumps(v, ensure_ascii=False))
                            else:
                                vals.append(v)
                        vals.append(app_id)
                        await cur.execute(
                            f"UPDATE integration_apps SET {', '.join(cols)} WHERE app_id = %s",
                            vals,
                        )
                    if provider_codes is not None:
                        await cur.execute("DELETE FROM integration_app_providers WHERE app_id = %s", (app_id,))
                        clean_codes = sorted({c.strip().upper() for c in provider_codes if c and c.strip()})
                        for code in clean_codes:
                            await cur.execute(
                                "INSERT INTO integration_app_providers (app_id, provider_code) VALUES (%s, %s)",
                                (app_id, code),
                            )
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        return await IntegrationRepository.get_app(app_id)

    @staticmethod
    async def set_app_logo_key(app_id: str, logo_object_key: str) -> None:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "UPDATE integration_apps SET logo_object_key = %s WHERE app_id = %s",
                    (logo_object_key, app_id),
                )

    @staticmethod
    async def list_user_connections(user_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT c.connection_id, c.user_id, c.app_id, c.provider_code,
                           c.account_identifier, c.label, c.linked_wallet_id,
                           c.metadata, c.status, c.created_at, c.updated_at,
                           a.name AS app_name, a.app_group, a.brand_color,
                           a.identifier_mask_mode, a.creates_wallet, a.logo_object_key
                    FROM integration_connections c
                    INNER JOIN integration_apps a ON a.app_id = c.app_id
                    WHERE c.user_id = %s
                    ORDER BY c.created_at DESC
                    """,
                    (user_id,),
                )
                rows = await cur.fetchall()
                return [_hydrate_connection_row(r) for r in rows]

    @staticmethod
    async def get_connection(connection_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if user_id:
                    await cur.execute(
                        """
                        SELECT c.connection_id, c.user_id, c.app_id, c.provider_code,
                               c.account_identifier, c.label, c.linked_wallet_id,
                               c.metadata, c.status, c.created_at, c.updated_at,
                               a.name AS app_name, a.app_group, a.brand_color,
                               a.identifier_mask_mode, a.creates_wallet, a.logo_object_key
                        FROM integration_connections c
                        INNER JOIN integration_apps a ON a.app_id = c.app_id
                        WHERE c.connection_id = %s AND c.user_id = %s
                        """,
                        (connection_id, user_id),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT c.connection_id, c.user_id, c.app_id, c.provider_code,
                               c.account_identifier, c.label, c.linked_wallet_id,
                               c.metadata, c.status, c.created_at, c.updated_at,
                               a.name AS app_name, a.app_group, a.brand_color,
                               a.identifier_mask_mode, a.creates_wallet, a.logo_object_key
                        FROM integration_connections c
                        INNER JOIN integration_apps a ON a.app_id = c.app_id
                        WHERE c.connection_id = %s
                        """,
                        (connection_id,),
                    )
                row = await cur.fetchone()
                return _hydrate_connection_row(row) if row else None

    @staticmethod
    async def get_connection_by_wallet(wallet_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if user_id:
                    await cur.execute(
                        "SELECT * FROM integration_connections WHERE linked_wallet_id = %s AND user_id = %s",
                        (wallet_id, user_id),
                    )
                else:
                    await cur.execute(
                        "SELECT * FROM integration_connections WHERE linked_wallet_id = %s",
                        (wallet_id,),
                    )
                row = await cur.fetchone()
                return _hydrate_connection_row(row) if row else None

    @staticmethod
    async def find_duplicate_connection(
        user_id: str, app_id: str, provider_code: Optional[str], account_identifier: str
    ) -> Optional[Dict[str, Any]]:
        scope = (provider_code or "").strip().upper()
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT connection_id FROM integration_connections
                    WHERE user_id = %s AND app_id = %s AND provider_scope = %s AND account_identifier = %s
                    """,
                    (user_id, app_id, scope, account_identifier),
                )
                return await cur.fetchone()

    @staticmethod
    async def insert_connection(data: Dict[str, Any]) -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO integration_connections (
                        connection_id, user_id, app_id, provider_code, account_identifier,
                        label, linked_wallet_id, metadata, encrypted_credentials, status
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["connection_id"],
                        data["user_id"],
                        data["app_id"],
                        data.get("provider_code"),
                        data["account_identifier"],
                        data.get("label"),
                        data.get("linked_wallet_id"),
                        json.dumps(data.get("metadata") or {}, ensure_ascii=False),
                        data.get("encrypted_credentials"),
                        data.get("status", "ACTIVE"),
                    ),
                )
        created = await IntegrationRepository.get_connection(data["connection_id"], data["user_id"])
        assert created is not None
        return created

    @staticmethod
    async def update_connection(connection_id: str, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not updates:
            return await IntegrationRepository.get_connection(connection_id, user_id)
        cols = [f"{k} = %s" for k in updates]
        vals = list(updates.values()) + [connection_id, user_id]
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    f"UPDATE integration_connections SET {', '.join(cols)} WHERE connection_id = %s AND user_id = %s",
                    vals,
                )
        return await IntegrationRepository.get_connection(connection_id, user_id)

    @staticmethod
    async def delete_connection(connection_id: str, user_id: Optional[str] = None) -> bool:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                if user_id:
                    affected = await cur.execute(
                        "DELETE FROM integration_connections WHERE connection_id = %s AND user_id = %s",
                        (connection_id, user_id),
                    )
                else:
                    affected = await cur.execute(
                        "DELETE FROM integration_connections WHERE connection_id = %s",
                        (connection_id,),
                    )
                return affected > 0

    @staticmethod
    async def delete_user_connections(user_id: str) -> int:
        async with db_pool.acquire() as conn:
            async with conn.cursor() as cur:
                affected = await cur.execute(
                    "DELETE FROM integration_connections WHERE user_id = %s",
                    (user_id,),
                )
                return int(affected)

    @staticmethod
    async def get_platform_stats() -> Dict[str, Any]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM integration_apps) AS total_apps,
                        (SELECT COUNT(*) FROM integration_apps WHERE is_enabled = TRUE) AS enabled_apps,
                        (SELECT COUNT(*) FROM integration_connections) AS total_connections,
                        (SELECT COUNT(DISTINCT user_id) FROM integration_connections) AS connected_users
                    """
                )
                row = await cur.fetchone() or {}
                return {
                    "total_apps": int(row.get("total_apps") or 0),
                    "enabled_apps": int(row.get("enabled_apps") or 0),
                    "total_connections": int(row.get("total_connections") or 0),
                    "connected_users": int(row.get("connected_users") or 0),
                }

    @staticmethod
    async def find_connections_by_app_and_identifier(
        app_id: str,
        account_identifier: str,
        provider_code: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                if provider_code:
                    await cur.execute(
                        """
                        SELECT * FROM integration_connections
                        WHERE app_id = %s AND provider_scope = %s AND account_identifier = %s AND status = 'ACTIVE'
                        """,
                        (app_id, provider_code.strip().upper(), account_identifier),
                    )
                else:
                    await cur.execute(
                        """
                        SELECT * FROM integration_connections
                        WHERE app_id = %s AND account_identifier = %s AND status = 'ACTIVE'
                        """,
                        (app_id, account_identifier),
                    )
                rows = await cur.fetchall()
                return [_hydrate_connection_row(r) for r in rows]

    @staticmethod
    async def upsert_synced_items(connection_id: str, items: List[Dict[str, Any]]) -> int:
        if not items:
            return 0
        import uuid

        upserted = 0
        async with db_pool.acquire() as conn:
            await conn.begin()
            try:
                async with conn.cursor() as cur:
                    for it in items:
                        await cur.execute(
                            """
                            INSERT INTO integration_synced_items (
                                item_id, connection_id, external_item_id, item_kind,
                                title, period_label, amount, item_status, occurred_or_due_at, raw_payload
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            ON DUPLICATE KEY UPDATE
                                title = VALUES(title),
                                period_label = VALUES(period_label),
                                amount = VALUES(amount),
                                item_status = VALUES(item_status),
                                occurred_or_due_at = VALUES(occurred_or_due_at),
                                raw_payload = VALUES(raw_payload)
                            """,
                            (
                                str(uuid.uuid4()),
                                connection_id,
                                str(it["external_item_id"])[:100],
                                it.get("item_kind", "BILL"),
                                str(it["title"])[:255],
                                (str(it["period_label"])[:60] if it.get("period_label") is not None else None),
                                it["amount"],
                                str(it.get("item_status", "UNPAID")).upper()[:30],
                                (str(it["occurred_or_due_at"])[:40] if it.get("occurred_or_due_at") else None),
                                json.dumps(it.get("raw_payload") or {}, ensure_ascii=False),
                            ),
                        )
                        upserted += 1
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise
        return upserted

    @staticmethod
    async def list_synced_items(connection_id: str) -> List[Dict[str, Any]]:
        async with db_pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cur:
                await cur.execute(
                    """
                    SELECT item_id, connection_id, external_item_id, item_kind,
                           title, period_label, amount, item_status, occurred_or_due_at,
                           raw_payload, synced_at
                    FROM integration_synced_items
                    WHERE connection_id = %s
                    ORDER BY synced_at DESC, external_item_id DESC
                    """,
                    (connection_id,),
                )
                rows = await cur.fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["amount"] = float(d["amount"])
                    d["raw_payload"] = _parse_json(d.get("raw_payload"), {})
                    if d.get("synced_at"):
                        d["synced_at"] = (
                            d["synced_at"].isoformat()
                            if hasattr(d["synced_at"], "isoformat")
                            else str(d["synced_at"])
                        )
                    out.append(d)
                return out
