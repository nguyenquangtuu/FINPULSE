import logging
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional
import httpx

from app.core.config import settings
from app.core.errors import AppError
from app.core.logo_storage import (
    DEFAULT_APP_SVG_SPECS,
    build_default_app_svg,
    ensure_default_app_logos_in_minio,
    fetch_app_logo_bytes,
    load_bundled_official_logo,
    upload_app_logo_bytes,
)
from app.core.masking import format_masked_identifier, normalize_identifier
from app.core.vault import vault
from app.integrations.drivers import get_driver, list_registered_drivers
from app.integrations.repository import IntegrationRepository

logger = logging.getLogger("integration-service.service")

_http_client: Optional[httpx.AsyncClient] = None


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, connect=3.0),
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=15),
        )
    return _http_client


async def close_http_client() -> None:
    global _http_client
    if _http_client is not None and not _http_client.is_closed:
        await _http_client.aclose()
    _http_client = None


def _build_logo_url(app_row: Dict[str, Any]) -> str:
    ts = str(app_row.get("updated_at") or "").replace(":", "").replace("-", "").replace(" ", "")[-10:]
    suffix = f"?v={ts}" if ts else ""
    return f"/api/integrations/apps/{app_row['app_id']}/logo{suffix}"


def _serialize_app_public(app_row: Dict[str, Any]) -> Dict[str, Any]:
    field_defs = app_row.get("field_definitions") or {}
    return {
        "app_id": app_row["app_id"],
        "name": app_row["name"],
        "vendor": app_row.get("vendor") or "FINPULSE Hub",
        "app_group": app_row["app_group"],
        "driver_key": app_row["driver_key"],
        "description": app_row.get("description") or "",
        "badge_text": app_row.get("badge_text") or "",
        "brand_color": app_row.get("brand_color") or "#10B981",
        "logo_url": _build_logo_url(app_row),
        "has_custom_logo": bool(app_row.get("logo_object_key")),
        "supports_all_providers": bool(app_row.get("supports_all_providers")),
        "provider_codes": app_row.get("provider_codes") or [],
        "creates_wallet": bool(app_row.get("creates_wallet")),
        "identifier_mask_mode": app_row.get("identifier_mask_mode") or "LAST4",
        "link_fields": field_defs.get("link_fields") or [],
        "public_config": app_row.get("public_config") or {},
        "is_enabled": bool(app_row.get("is_enabled")),
        "display_order": int(app_row.get("display_order") or 100),
    }


def _serialize_app_admin(app_row: Dict[str, Any]) -> Dict[str, Any]:
    base = _serialize_app_public(app_row)
    field_defs = app_row.get("field_definitions") or {}
    secret_fields = field_defs.get("secret_fields") or []
    decrypted = vault.decrypt_dict(app_row.get("encrypted_secrets"))

    secret_status = {}
    for sf in secret_fields:
        k = sf.get("key")
        if not k:
            continue
        raw_val = decrypted.get(k, "")
        secret_status[k] = {
            "configured": bool(raw_val),
            "masked_preview": vault.mask_secret_preview(raw_val, is_secret=bool(sf.get("is_secret", True))),
        }

    # Include any extra keys stored in vault even if not listed in secret_fields
    for k, raw_val in decrypted.items():
        if k not in secret_status:
            secret_status[k] = {
                "configured": bool(raw_val),
                "masked_preview": vault.mask_secret_preview(raw_val, is_secret=True),
            }

    base["secret_fields"] = secret_fields
    base["secret_status"] = secret_status
    base["has_encrypted_secrets"] = bool(app_row.get("encrypted_secrets"))
    base["total_connections"] = int(app_row.get("total_connections") or 0)
    base["created_at"] = app_row.get("created_at")
    base["updated_at"] = app_row.get("updated_at")
    return base


def _serialize_connection_dto(conn_row: Dict[str, Any]) -> Dict[str, Any]:
    mask_mode = conn_row.get("identifier_mask_mode") or "LAST4"
    raw_ident = conn_row.get("account_identifier") or ""
    return {
        "connection_id": conn_row["connection_id"],
        "user_id": conn_row["user_id"],
        "app_id": conn_row["app_id"],
        "app_name": conn_row.get("app_name") or conn_row["app_id"],
        "app_group": conn_row.get("app_group") or "BANKING",
        "app_brand_color": conn_row.get("brand_color") or "#10B981",
        "app_logo_url": f"/api/integrations/apps/{conn_row['app_id']}/logo",
        "provider_code": conn_row.get("provider_code"),
        # Derived dynamically on the fly — never stored redundantly in DB!
        "masked_identifier": format_masked_identifier(raw_ident, mask_mode),
        "identifier_mask_mode": mask_mode,
        "label": conn_row.get("label") or "",
        "linked_wallet_id": conn_row.get("linked_wallet_id"),
        "creates_wallet": bool(conn_row.get("creates_wallet")),
        "metadata": conn_row.get("metadata") or {},
        "status": conn_row.get("status") or "ACTIVE",
        "created_at": conn_row.get("created_at"),
        "updated_at": conn_row.get("updated_at"),
    }


class IntegrationService:
    @staticmethod
    async def bootstrap_startup_assets() -> None:
        """Seeds initial SePay env secrets into encrypted vault (if DB empty) and seeds default app logos into MinIO."""
        apps = await IntegrationRepository.list_apps(include_disabled=True)
        seeded_logos = await ensure_default_app_logos_in_minio(apps)
        for app_id, obj_key in seeded_logos.items():
            await IntegrationRepository.set_app_logo_key(app_id, obj_key)

        # Bootstrap initial encrypted secrets & MockProviders base_url once if not yet stored in DB
        default_mock_configs: Dict[str, tuple[Dict[str, Any], Dict[str, str]]] = {
            "sepay": (
                {},
                {
                    "client_id": settings.SEPAY_CLIENT_ID,
                    "client_secret": settings.SEPAY_CLIENT_SECRET,
                    "webhook_secret": settings.SEPAY_WEBHOOK_SECRET,
                    "ipn_api_key": settings.SEPAY_IPN_API_KEY,
                },
            ),
            "evn_electric": (
                {"env": "sandbox", "base_url": "http://mock-providers:9101", "biller_type": "ELECTRICITY"},
                {"agency_code": "EVN_FINPULSE", "api_secret": "evn_hmac_secret_2026"},
            ),
            "sawaco_water": (
                {"env": "sandbox", "base_url": "http://mock-providers:9102", "biller_type": "WATER"},
                {"api_token": "sawaco_static_token_2026"},
            ),
            "fpt_internet": (
                {"env": "sandbox", "base_url": "http://mock-providers:9103", "biller_type": "INTERNET"},
                {"client_id": "fpt_finpulse_client", "telecom_api_key": "fpt_oauth_secret_2026"},
            ),
            "openbanking_vn": (
                {"env": "sandbox", "base_url": "http://mock-providers:9104"},
                {"client_id": "OB-FINPULSE", "client_secret": "openbank_partner_secret_2026"},
            ),
            "momo_wallet": (
                {"env": "sandbox", "base_url": "http://mock-providers:9104"},
                {"partner_code": "MOMO_FINPULSE", "secret_key": "openbank_partner_secret_2026"},
            ),
            "zalopay_wallet": (
                {"env": "sandbox", "base_url": "http://mock-providers:9104"},
                {"app_id_key": "ZALO_FINPULSE", "key1": "openbank_partner_secret_2026"},
            ),
            "tdtu_tuition": (
                {"env": "sandbox", "base_url": "http://host.docker.internal:8877", "biller_type": "TUITION"},
                {
                    "partner_id": "FINPULSE_PARTNER",
                    "partner_secret": "tdtu_tuition_partner_secret_2026",
                    "webhook_secret": "finpulse_tdtu_push_secret_2026",
                },
            ),
        }
        apps_by_id = {a["app_id"]: a for a in apps}
        for target_id, (pub_patch, sec_map) in default_mock_configs.items():
            row = apps_by_id.get(target_id)
            if not row:
                continue
            row_updates: Dict[str, Any] = {}
            if not row.get("encrypted_secrets"):
                cipher = vault.encrypt_dict(sec_map)
                if cipher:
                    row_updates["encrypted_secrets"] = cipher
            cur_pub = dict(row.get("public_config") or {})
            if pub_patch and (not cur_pub.get("base_url") or "sandbox.openbanking.vn" in str(cur_pub.get("base_url", "")) or "test-payment.momo.vn" in str(cur_pub.get("base_url", "")) or "sb-openapi.zalopay.vn" in str(cur_pub.get("base_url", ""))):
                cur_pub.update(pub_patch)
                row_updates["public_config"] = cur_pub
            if row_updates:
                await IntegrationRepository.update_app(target_id, row_updates)

    @staticmethod
    async def list_public_apps(user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        apps = await IntegrationRepository.list_apps(include_disabled=False)
        user_counts: Dict[str, int] = {}
        if user_id:
            conns = await IntegrationRepository.list_user_connections(user_id)
            for c in conns:
                user_counts[c["app_id"]] = user_counts.get(c["app_id"], 0) + 1

        result = []
        for a in apps:
            dto = _serialize_app_public(a)
            dto["user_connection_count"] = user_counts.get(a["app_id"], 0)
            result.append(dto)
        return result

    @staticmethod
    async def get_app_logo_content(app_id: str) -> tuple[bytes, str]:
        app_row = await IntegrationRepository.get_app(app_id)
        if not app_row:
            raise AppError("APP_NOT_FOUND", "Không tìm thấy ứng dụng tích hợp", status_code=404)
        obj_key = app_row.get("logo_object_key")
        if obj_key:
            try:
                return await fetch_app_logo_bytes(obj_key)
            except AppError:
                pass
        bundled = load_bundled_official_logo(app_id)
        if bundled:
            return bundled[0], bundled[1]
        # Resilient SVG fallback if MinIO object was pruned
        c1, c2, text = DEFAULT_APP_SVG_SPECS.get(
            app_id,
            (app_row.get("brand_color") or "#10B981", "#0F172A", (app_row.get("name") or "AP")[:2].upper()),
        )
        return build_default_app_svg(c1, c2, text), "image/svg+xml"

    @staticmethod
    async def list_user_connections(user_id: str) -> List[Dict[str, Any]]:
        rows = await IntegrationRepository.list_user_connections(user_id)
        return [_serialize_connection_dto(r) for r in rows]

    @staticmethod
    async def create_connection(user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        app_id = payload["app_id"].strip()
        app_row = await IntegrationRepository.get_app(app_id)
        if not app_row or not app_row.get("is_enabled"):
            raise AppError("APP_NOT_AVAILABLE", "Ứng dụng liên kết không tồn tại hoặc đang tạm ngưng", status_code=404)

        raw_provider = (payload.get("provider_code") or "").strip().upper() or None
        allowed_codes = app_row.get("provider_codes") or []

        if app_row["app_group"] == "BANKING":
            if not raw_provider:
                raise AppError("PROVIDER_REQUIRED", "Vui lòng chọn ngân hàng cần liên kết", status_code=400)
            if not app_row.get("supports_all_providers") and allowed_codes and raw_provider not in allowed_codes:
                raise AppError(
                    "PROVIDER_NOT_SUPPORTED",
                    f"Ứng dụng {app_row['name']} hiện chưa hỗ trợ mã ngân hàng {raw_provider}",
                    status_code=400,
                )
        elif app_row["app_group"] == "E_WALLET":
            if not raw_provider and len(allowed_codes) == 1:
                raw_provider = allowed_codes[0]
            elif raw_provider and not app_row.get("supports_all_providers") and allowed_codes and raw_provider not in allowed_codes:
                raise AppError(
                    "PROVIDER_NOT_SUPPORTED",
                    f"Ứng dụng {app_row['name']} không khớp với nhà cung cấp ví {raw_provider}",
                    status_code=400,
                )

        app_secrets = vault.decrypt_dict(app_row.get("encrypted_secrets"))
        driver = get_driver(app_row["driver_key"])
        prepared = await driver.validate_and_prepare_link(
            app_record=app_row,
            provider_code=raw_provider,
            raw_identifier=payload["account_identifier"],
            metadata=payload.get("metadata") or {},
            app_secrets=app_secrets,
        )
        norm_identifier = prepared["normalized_identifier"]

        dup = await IntegrationRepository.find_duplicate_connection(
            user_id=user_id,
            app_id=app_id,
            provider_code=raw_provider,
            account_identifier=norm_identifier,
        )
        if dup:
            raise AppError(
                "DUPLICATE_CONNECTION",
                "Tài khoản hoặc mã khách hàng này đã được liên kết trên ứng dụng này rồi",
                status_code=409,
            )

        connection_id = str(uuid.uuid4())
        masked_preview = format_masked_identifier(norm_identifier, app_row.get("identifier_mask_mode", "LAST4"))
        custom_label = (payload.get("label") or "").strip() or None
        linked_wallet_id: Optional[str] = None

        # If this app creates/links a financial wallet (BANKING / E_WALLET), coordinate atomically with finance-core-service
        if app_row.get("creates_wallet"):
            wallet_type = "E_WALLET" if app_row["app_group"] == "E_WALLET" else "BANK"
            icon_kind = "ewallet" if wallet_type == "E_WALLET" else "bank"
            icon_token = f"{icon_kind}:{raw_provider}" if raw_provider else ("Smartphone" if wallet_type == "E_WALLET" else "Building2")
            default_wallet_name = custom_label or (
                f"{raw_provider} ({masked_preview})" if raw_provider else f"{app_row['name']} ({masked_preview})"
            )

            linked_wallet = await IntegrationService._ensure_linked_wallet_in_finance(
                user_id=user_id,
                connection_id=connection_id,
                app_id=app_id,
                target_wallet_id=(payload.get("target_wallet_id") or "").strip() or None,
                wallet_name=default_wallet_name[:100],
                wallet_type=wallet_type,
                icon=icon_token,
                color=app_row.get("brand_color") or "#2563EB",
                account_number=norm_identifier[:32],
                initial_balance=payload.get("initial_balance") or Decimal("0"),
            )
            linked_wallet_id = linked_wallet["wallet_id"]

        encrypted_conn_creds = vault.encrypt_dict(payload.get("connection_secrets") or {})

        try:
            created = await IntegrationRepository.insert_connection(
                {
                    "connection_id": connection_id,
                    "user_id": user_id,
                    "app_id": app_id,
                    "provider_code": raw_provider,
                    "account_identifier": norm_identifier,
                    "label": custom_label,
                    "linked_wallet_id": linked_wallet_id,
                    "metadata": prepared["metadata"],
                    "encrypted_credentials": encrypted_conn_creds,
                    "status": "ACTIVE",
                }
            )
        except Exception:
            # Compensating action (Saga rollback): remove/unlink wallet if DB insert fails
            if linked_wallet_id:
                await IntegrationService._cascade_delete_wallet_in_finance(linked_wallet_id, user_id)
            raise

        return _serialize_connection_dto(created)

    @staticmethod
    async def update_connection(connection_id: str, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        existing = await IntegrationRepository.get_connection(connection_id, user_id)
        if not existing:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)
        updates = {}
        if "label" in payload and payload["label"] is not None:
            updates["label"] = payload["label"].strip() or None
        if "status" in payload and payload["status"] is not None:
            updates["status"] = payload["status"]
        updated = await IntegrationRepository.update_connection(connection_id, user_id, updates)
        assert updated is not None
        return _serialize_connection_dto(updated)

    @staticmethod
    async def delete_connection_with_cascade(
        connection_id: str, user_id: str, cascade_to_finance: bool = True
    ) -> Dict[str, Any]:
        existing = await IntegrationRepository.get_connection(connection_id, user_id)
        if not existing:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết cần gỡ bỏ", status_code=404)

        linked_wallet_id = existing.get("linked_wallet_id")
        await IntegrationRepository.delete_connection(connection_id, user_id)

        wallet_removed = False
        if cascade_to_finance and linked_wallet_id:
            wallet_removed = await IntegrationService._cascade_delete_wallet_in_finance(linked_wallet_id, user_id)

        return {
            "connection_id": connection_id,
            "linked_wallet_id": linked_wallet_id,
            "wallet_removed": wallet_removed,
        }

    @staticmethod
    async def delete_connection_by_wallet_internal(wallet_id: str, user_id: Optional[str] = None) -> bool:
        """Called internally by finance-core-service when a user deletes/archives a linked wallet on /wallets."""
        conn = await IntegrationRepository.get_connection_by_wallet(wallet_id, user_id)
        if not conn:
            return False
        return await IntegrationRepository.delete_connection(conn["connection_id"], conn["user_id"])

    # --- EXTERNAL DATA PULL & INBOUND WEBHOOK PUSH APIS ---
    @staticmethod
    async def sync_connection_from_provider(connection_id: str, user_id: str) -> Dict[str, Any]:
        conn = await IntegrationRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)
        app_row = await IntegrationRepository.get_app(conn["app_id"])
        if not app_row:
            raise AppError("APP_NOT_FOUND", "Không tìm thấy cấu hình ứng dụng", status_code=404)

        app_secrets = vault.decrypt_dict(app_row.get("encrypted_secrets"))
        driver = get_driver(app_row["driver_key"])
        client = get_http_client()
        fetched_items = await driver.fetch_external_items(
            http_client=client,
            app_record=app_row,
            connection=conn,
            app_secrets=app_secrets,
        )
        upserted = await IntegrationRepository.upsert_synced_items(connection_id, fetched_items)
        stored_items = await IntegrationRepository.list_synced_items(connection_id)
        return {
            "connection_id": connection_id,
            "app_id": conn["app_id"],
            "fetched_count": upserted,
            "items": stored_items,
        }

    @staticmethod
    async def list_connection_synced_items(connection_id: str, user_id: str) -> List[Dict[str, Any]]:
        conn = await IntegrationRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)
        return await IntegrationRepository.list_synced_items(connection_id)

    @staticmethod
    async def ingest_inbound_webhook_push(
        app_id: str,
        provided_secret: Optional[str],
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        import hmac as _hmac

        app_row = await IntegrationRepository.get_app(app_id)
        if not app_row or not app_row.get("is_enabled"):
            raise AppError("APP_NOT_AVAILABLE", "Ứng dụng không tồn tại hoặc đang tạm ngưng", status_code=404)

        secrets_map = vault.decrypt_dict(app_row.get("encrypted_secrets"))
        expected_secret = (
            secrets_map.get("webhook_secret")
            or secrets_map.get("partner_secret")
            or secrets_map.get("secure_token")
            or secrets_map.get("api_secret")
            or secrets_map.get("api_token")
        )
        if expected_secret:
            if not provided_secret or not _hmac.compare_digest(provided_secret.strip(), expected_secret):
                raise AppError("INVALID_WEBHOOK_SECRET", "Khóa xác thực Webhook (X-Webhook-Secret) không hợp lệ", status_code=401)

        norm_ident = normalize_identifier(
            payload["account_identifier"],
            app_row.get("identifier_mask_mode", "LAST4"),
        )
        matching_conns = await IntegrationRepository.find_connections_by_app_and_identifier(
            app_id=app_id,
            account_identifier=norm_ident,
            provider_code=payload.get("provider_code"),
        )
        total_upserted = 0
        items_to_save = payload.get("items") or []
        for c in matching_conns:
            total_upserted += await IntegrationRepository.upsert_synced_items(c["connection_id"], items_to_save)

        return {
            "app_id": app_id,
            "matched_connections": len(matching_conns),
            "upserted_items": total_upserted,
        }

    # --- ADMIN APP MANAGEMENT ---
    @staticmethod
    async def list_admin_apps() -> Dict[str, Any]:
        apps = await IntegrationRepository.list_apps(include_disabled=True)
        return {
            "apps": [_serialize_app_admin(a) for a in apps],
            "drivers": list_registered_drivers(),
        }

    @staticmethod
    async def create_admin_app(payload: Dict[str, Any]) -> Dict[str, Any]:
        app_id = payload["app_id"].strip().lower()
        existing = await IntegrationRepository.get_app(app_id)
        if existing:
            raise AppError("APP_ID_EXISTS", f"Mã ứng dụng '{app_id}' đã tồn tại trong hệ thống", status_code=409)

        default_link_fields = payload.get("link_fields")
        if not default_link_fields:
            label = "Mã khách hàng / Mã hợp đồng" if payload["app_group"] == "UTILITY_BILL" else "Số tài khoản / Định danh"
            ftype = "text" if payload["app_group"] == "UTILITY_BILL" else "digits"
            default_link_fields = [
                {"key": "account_identifier", "label": label, "type": ftype, "placeholder": "", "required": True}
            ]
        else:
            default_link_fields = [f.model_dump() if hasattr(f, "model_dump") else f for f in default_link_fields]

        secret_fields = [
            f.model_dump() if hasattr(f, "model_dump") else f for f in (payload.get("secret_fields") or [])
        ]
        if not secret_fields:
            secret_fields = [
                {"key": "client_id", "label": "Client ID / Partner Code", "is_secret": False, "placeholder": ""},
                {"key": "client_secret", "label": "Client Secret / API Key", "is_secret": True, "placeholder": ""},
                {"key": "webhook_secret", "label": "Webhook Secret", "is_secret": True, "placeholder": ""},
            ]

        encrypted_secrets = vault.encrypt_dict(payload.get("secrets") or {})

        # Seed default SVG logo into MinIO for new app
        svg_bytes = build_default_app_svg(
            payload.get("brand_color") or "#10B981",
            "#0F172A",
            payload["name"][:2].upper(),
        )
        logo_key: Optional[str] = None
        try:
            logo_key, _ = await upload_app_logo_bytes(app_id, svg_bytes)
        except Exception as exc:
            logger.warning("Could not seed initial MinIO logo for custom app %s: %s", app_id, exc)

        created = await IntegrationRepository.create_app(
            data={
                "app_id": app_id,
                "name": payload["name"].strip(),
                "vendor": payload.get("vendor", "FINPULSE Hub").strip(),
                "app_group": payload["app_group"],
                "driver_key": payload.get("driver_key", "GENERIC_DRIVER").strip().upper(),
                "description": (payload.get("description") or "").strip(),
                "badge_text": (payload.get("badge_text") or "").strip(),
                "brand_color": payload.get("brand_color") or "#10B981",
                "logo_object_key": logo_key,
                "supports_all_providers": bool(payload.get("supports_all_providers", False)),
                "creates_wallet": bool(payload.get("creates_wallet", payload["app_group"] != "UTILITY_BILL")),
                "identifier_mask_mode": payload.get("identifier_mask_mode", "LAST4"),
                "field_definitions": {
                    "link_fields": default_link_fields,
                    "secret_fields": secret_fields,
                },
                "public_config": payload.get("public_config") or {},
                "encrypted_secrets": encrypted_secrets,
                "is_enabled": bool(payload.get("is_enabled", True)),
                "display_order": int(payload.get("display_order", 100)),
            },
            provider_codes=payload.get("provider_codes") or [],
        )
        return _serialize_app_admin(created)

    @staticmethod
    async def update_admin_app(app_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        existing = await IntegrationRepository.get_app(app_id)
        if not existing:
            raise AppError("APP_NOT_FOUND", "Không tìm thấy ứng dụng tích hợp", status_code=404)

        updates: Dict[str, Any] = {}
        for direct_field in (
            "name",
            "vendor",
            "app_group",
            "driver_key",
            "description",
            "badge_text",
            "brand_color",
            "supports_all_providers",
            "creates_wallet",
            "identifier_mask_mode",
            "public_config",
            "is_enabled",
            "display_order",
        ):
            if direct_field in payload and payload[direct_field] is not None:
                val = payload[direct_field]
                if isinstance(val, str) and direct_field in ("name", "vendor", "driver_key"):
                    val = val.strip()
                    if direct_field == "driver_key":
                        val = val.upper()
                updates[direct_field] = val

        cur_defs = dict(existing.get("field_definitions") or {"link_fields": [], "secret_fields": []})
        defs_changed = False
        if payload.get("link_fields") is not None:
            cur_defs["link_fields"] = [
                f.model_dump() if hasattr(f, "model_dump") else f for f in payload["link_fields"]
            ]
            defs_changed = True
        if payload.get("secret_fields") is not None:
            cur_defs["secret_fields"] = [
                f.model_dump() if hasattr(f, "model_dump") else f for f in payload["secret_fields"]
            ]
            defs_changed = True
        if defs_changed:
            updates["field_definitions"] = cur_defs

        if payload.get("secrets") is not None or payload.get("clear_secret_keys"):
            current_secrets = vault.decrypt_dict(existing.get("encrypted_secrets"))
            for k in payload.get("clear_secret_keys") or []:
                current_secrets.pop(k, None)
            for k, v in (payload.get("secrets") or {}).items():
                if v is not None and str(v).strip() != "":
                    current_secrets[str(k)] = str(v).strip()
            updates["encrypted_secrets"] = vault.encrypt_dict(current_secrets)

        updated = await IntegrationRepository.update_app(
            app_id=app_id,
            updates=updates,
            provider_codes=payload.get("provider_codes"),
        )
        assert updated is not None
        return _serialize_app_admin(updated)

    @staticmethod
    async def upload_admin_app_logo(app_id: str, raw_bytes: bytes) -> Dict[str, Any]:
        existing = await IntegrationRepository.get_app(app_id)
        if not existing:
            raise AppError("APP_NOT_FOUND", "Không tìm thấy ứng dụng tích hợp", status_code=404)
        obj_key, _ = await upload_app_logo_bytes(app_id, raw_bytes)
        await IntegrationRepository.set_app_logo_key(app_id, obj_key)
        refreshed = await IntegrationRepository.get_app(app_id)
        assert refreshed is not None
        return _serialize_app_admin(refreshed)

    # --- INTER-SERVICE CALLS TO FINANCE-CORE-SERVICE ---
    @staticmethod
    async def _ensure_linked_wallet_in_finance(
        user_id: str,
        connection_id: str,
        app_id: str,
        target_wallet_id: Optional[str],
        wallet_name: str,
        wallet_type: str,
        icon: str,
        color: str,
        account_number: str,
        initial_balance: Decimal,
    ) -> Dict[str, Any]:
        client = get_http_client()
        try:
            resp = await client.post(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/wallets/link-integration",
                json={
                    "user_id": user_id,
                    "connection_id": connection_id,
                    "app_id": app_id,
                    "target_wallet_id": target_wallet_id,
                    "name": wallet_name,
                    "wallet_type": wallet_type,
                    "icon": icon,
                    "color": color,
                    "account_number": account_number,
                    "initial_balance": str(initial_balance),
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=6.0,
            )
        except Exception as exc:
            logger.error("Failed connecting to finance-core-service for wallet link: %s", exc)
            raise AppError(
                "FINANCE_SERVICE_UNAVAILABLE",
                "Không thể kết nối dịch vụ Ví tài chính để khởi tạo ví đồng bộ",
                status_code=503,
            ) from exc

        if resp.status_code != 200:
            try:
                err_obj = resp.json().get("error") or {}
                raise AppError(
                    err_obj.get("code", "WALLET_LINK_FAILED"),
                    err_obj.get("message", "Không thể liên kết Ví tài chính"),
                    status_code=resp.status_code,
                )
            except AppError:
                raise
            except Exception:
                raise AppError("WALLET_LINK_FAILED", "Không thể khởi tạo Ví đồng bộ", status_code=502)

        return resp.json()["data"]

    @staticmethod
    async def _cascade_delete_wallet_in_finance(wallet_id: str, user_id: str) -> bool:
        client = get_http_client()
        try:
            resp = await client.delete(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/wallets/{wallet_id}/cascade-unlink",
                params={"user_id": user_id},
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=6.0,
            )
            return resp.status_code == 200
        except Exception as exc:
            logger.warning("Cascade delete wallet %s failed: %s", wallet_id, exc)
            return False
