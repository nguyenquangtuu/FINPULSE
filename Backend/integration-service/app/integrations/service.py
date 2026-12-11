from datetime import datetime, timedelta, timezone
import asyncio
import hashlib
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
from app.integrations.adapters import (
    get_adapter_for_app,
    list_registered_adapters,
)
from app.integrations.categorizer import match_best_category_id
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


def _build_sync_idempotency_key(
    user_id: str,
    app_id: str,
    provider_code: Optional[str],
    account_identifier: str,
    external_item_id: str,
) -> str:
    """Khóa chống trùng ổn định theo TÀI KHOẢN THẬT (không phụ thuộc connection_id).

    Ngắt kết nối rồi kết nối lại cùng một tài khoản sẽ sinh connection_id mới; nếu khóa
    phụ thuộc connection_id thì toàn bộ sao kê cũ bị ghi trùng vào Sổ thu chi.
    """
    scope = "|".join(
        [
            str(user_id or ""),
            str(app_id or "").lower(),
            str(provider_code or "").upper(),
            str(account_identifier or "").strip().upper(),
            str(external_item_id or ""),
        ]
    )
    digest = hashlib.sha256(scope.encode("utf-8")).hexdigest()[:48]
    return f"ext:{digest}"


def _parse_iso_datetime_safe(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    for candidate in (s, s.replace("Z", "+00:00")):
        try:
            dt = datetime.fromisoformat(candidate)
            return dt.replace(tzinfo=None).isoformat()
        except Exception:
            pass
    # Try simple YYYY-MM-DD
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        try:
            dt = datetime.strptime(s[:10], "%Y-%m-%d")
            return dt.isoformat()
        except Exception:
            pass
    return None


def _serialize_app_public(app_row: Dict[str, Any]) -> Dict[str, Any]:
    field_defs = app_row.get("field_definitions") or {}
    adapter = get_adapter_for_app(app_row)
    status = adapter.get_integration_status(app_row)
    return {
        "app_id": app_row["app_id"],
        "name": app_row["name"],
        "vendor": app_row.get("vendor") or "FINPULSE Hub",
        "app_group": app_row["app_group"],
        "driver_key": app_row["driver_key"],
        "adapter_name": adapter.display_name,
        "protocol_label": adapter.protocol_label,
        "integration_status": status,
        "sample_hints": adapter.get_sample_hints(app_row),
        "description": app_row.get("description") or "",
        "badge_text": "Đang cập nhật" if status == "COMING_SOON" else (app_row.get("badge_text") or ""),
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
    base["badge_text"] = app_row.get("badge_text") or ""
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


def _is_item_historical(item: Dict[str, Any], conn_row: Dict[str, Any]) -> bool:
    """True when an item occurred strictly BEFORE the day the user linked this connection."""
    raw_item_dt = _parse_iso_datetime_safe(item.get("occurred_or_due_at"))
    raw_anchor = _parse_iso_datetime_safe(conn_row.get("sync_anchor_at") or conn_row.get("created_at"))
    if not raw_item_dt or not raw_anchor:
        return False
    try:
        return datetime.fromisoformat(raw_item_dt).date() < datetime.fromisoformat(raw_anchor).date()
    except Exception:
        return False


def _days_until_due(raw_due: Optional[str]) -> Optional[int]:
    iso = _parse_iso_datetime_safe(raw_due)
    if not iso:
        return None
    try:
        due_d = datetime.fromisoformat(iso).date()
        today_vn = datetime.now(timezone(timedelta(hours=7))).date()
        return (due_d - today_vn).days
    except Exception:
        return None


def _fmt_vnd_short(amount: Any) -> str:
    return f"{int(round(float(amount or 0))):,}".replace(",", ".") + " ₫"


def _serialize_connection_dto(
    conn_row: Dict[str, Any],
    synced_items: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    mask_mode = conn_row.get("identifier_mask_mode") or "LAST4"
    raw_ident = conn_row.get("account_identifier") or ""
    adapter = get_adapter_for_app(conn_row)
    raw_items = synced_items if synced_items is not None else []
    items = []
    for it in raw_items:
        enriched = dict(it)
        enriched["sync_resolution"] = enriched.get("sync_resolution") or (
            "RECORDED" if enriched.get("ledger_transaction_id") else "PENDING"
        )
        enriched["is_historical"] = _is_item_historical(enriched, conn_row)
        items.append(enriched)
    unpaid_bills = [it for it in items if it.get("item_kind") == "BILL" and it.get("item_status") != "PAID"]
    paid_bills = [it for it in items if it.get("item_kind") == "BILL" and it.get("item_status") == "PAID"]
    return {
        "connection_id": conn_row["connection_id"],
        "user_id": conn_row["user_id"],
        "app_id": conn_row["app_id"],
        "app_name": conn_row.get("app_name") or conn_row["app_id"],
        "app_group": conn_row.get("app_group") or "BANKING",
        "driver_key": conn_row.get("driver_key") or adapter.driver_key,
        "protocol_label": adapter.protocol_label,
        "integration_status": adapter.get_integration_status(conn_row),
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
        "auto_record_mode": conn_row.get("auto_record_mode") or "MANUAL",
        "default_expense_wallet_id": conn_row.get("default_expense_wallet_id"),
        "sync_anchor_at": conn_row.get("sync_anchor_at") or conn_row.get("created_at"),
        "last_synced_at": conn_row.get("last_synced_at"),
        "last_sync_error": conn_row.get("last_sync_error"),
        "consecutive_failures": int(conn_row.get("consecutive_failures") or 0),
        "synced_items": items,
        "unpaid_bill_count": len(unpaid_bills),
        "unpaid_bill_total": float(sum(float(it.get("amount") or 0) for it in unpaid_bills)),
        "paid_bill_count": len(paid_bills),
        "created_at": conn_row.get("created_at"),
        "updated_at": conn_row.get("updated_at"),
    }


class IntegrationService:
    @staticmethod
    async def bootstrap_startup_assets() -> None:
        """Runs idempotent schema upgrades, seeds encrypted secrets, and uploads official brand logos into MinIO."""
        await IntegrationRepository.ensure_adapter_schema_migrations()

        apps = await IntegrationRepository.list_apps(include_disabled=True)
        seeded_logos = await ensure_default_app_logos_in_minio(apps)
        for app_id, obj_key in seeded_logos.items():
            await IntegrationRepository.set_app_logo_key(app_id, obj_key)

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
            if pub_patch and (
                not cur_pub.get("base_url")
                or "sandbox.openbanking.vn" in str(cur_pub.get("base_url", ""))
                or "test-payment.momo.vn" in str(cur_pub.get("base_url", ""))
                or "sb-openapi.zalopay.vn" in str(cur_pub.get("base_url", ""))
            ):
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
        c1, c2, text = DEFAULT_APP_SVG_SPECS.get(
            app_id,
            (app_row.get("brand_color") or "#10B981", "#0F172A", (app_row.get("name") or "AP")[:2].upper()),
        )
        return build_default_app_svg(c1, c2, text), "image/svg+xml"

    @staticmethod
    async def list_user_connections(user_id: str) -> List[Dict[str, Any]]:
        rows = await IntegrationRepository.list_user_connections(user_id)
        items_by_conn = await IntegrationRepository.list_synced_items_for_connections(
            [r["connection_id"] for r in rows]
        )
        return [_serialize_connection_dto(r, items_by_conn.get(r["connection_id"], [])) for r in rows]

    @staticmethod
    async def create_connection(user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        app_id = payload["app_id"].strip()
        app_row = await IntegrationRepository.get_app(app_id)
        if not app_row or not app_row.get("is_enabled"):
            raise AppError("APP_NOT_AVAILABLE", "Ứng dụng liên kết không tồn tại hoặc đang tạm ngưng", status_code=404)

        adapter = get_adapter_for_app(app_row)
        if adapter.get_integration_status(app_row) == "COMING_SOON":
            raise AppError(
                "APP_COMING_SOON",
                f"Cổng kết nối tự động cho '{app_row['name']}' hiện đang được cập nhật và sẽ sớm ra mắt!",
                status_code=400,
            )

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
        client = get_http_client()
        verified = await adapter.verify_on_link(
            http_client=client,
            app_record=app_row,
            provider_code=raw_provider,
            raw_identifier=payload["account_identifier"],
            metadata=payload.get("metadata") or {},
            app_secrets=app_secrets,
        )
        norm_identifier = verified.normalized_identifier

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
        if not custom_label and verified.holder_name and not app_row.get("creates_wallet"):
            custom_label = f"{app_row['name']} — {verified.holder_name}"[:120]

        linked_wallet_id: Optional[str] = None
        if app_row.get("creates_wallet"):
            wallet_type = "E_WALLET" if app_row["app_group"] == "E_WALLET" else "BANK"
            icon_kind = "ewallet" if wallet_type == "E_WALLET" else "bank"
            icon_token = f"{icon_kind}:{raw_provider}" if raw_provider else ("Smartphone" if wallet_type == "E_WALLET" else "Building2")
            default_wallet_name = custom_label or (
                f"{raw_provider} ({masked_preview})" if raw_provider else f"{app_row['name']} ({masked_preview})"
            )
            effective_balance = (
                verified.actual_balance
                if verified.actual_balance is not None
                else (payload.get("initial_balance") or Decimal("0"))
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
                initial_balance=effective_balance,
            )
            linked_wallet_id = linked_wallet["wallet_id"]
            # If attaching to an existing manual wallet, immediately reconcile its balance to the real bank balance
            if payload.get("target_wallet_id") and verified.actual_balance is not None:
                await IntegrationService._reconcile_wallet_balance_in_finance(
                    wallet_id=linked_wallet_id,
                    user_id=user_id,
                    actual_balance=verified.actual_balance,
                    note=f"Đối chiếu số dư khi liên kết {raw_provider or app_row['name']}",
                )

        merged_metadata = dict(payload.get("metadata") or {})
        merged_metadata.update(verified.extra_metadata)

        conn_secrets = dict(payload.get("connection_secrets") or {})
        conn_secrets.update(verified.credentials_to_encrypt)
        encrypted_conn_creds = vault.encrypt_dict(conn_secrets)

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
                    "metadata": merged_metadata,
                    "encrypted_credentials": encrypted_conn_creds,
                    "status": "ACTIVE",
                }
            )
        except Exception:
            if linked_wallet_id:
                await IntegrationService._cascade_delete_wallet_in_finance(linked_wallet_id, user_id)
            raise

        # Immediately pull initial bills or account statement transactions right after link!
        # For newly linked bank/e-wallet accounts whose live balance was just synced onto the wallet,
        # historical statement transactions are recorded into `/transactions` with `adjust_wallet_balance=False`
        # so the wallet balance stays 100% accurate to the bank without double-subtracting past spending.
        synced_items: List[Dict[str, Any]] = []
        try:
            sync_res = await IntegrationService.sync_connection_from_provider(
                connection_id=connection_id,
                user_id=user_id,
                initial_link_snapshot=(verified.actual_balance is not None),
            )
            synced_items = sync_res.get("items") or []
        except Exception as exc:
            logger.warning("Initial sync after link for %s had warning: %s", connection_id, exc)

        refreshed = await IntegrationRepository.get_connection(connection_id, user_id)
        return _serialize_connection_dto(refreshed or created, synced_items)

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
        if "auto_record_mode" in payload and payload["auto_record_mode"] is not None:
            updates["auto_record_mode"] = payload["auto_record_mode"]
        if "default_expense_wallet_id" in payload:
            raw_wid = payload["default_expense_wallet_id"]
            updates["default_expense_wallet_id"] = (str(raw_wid).strip() or None) if raw_wid is not None else None
        if isinstance(payload.get("metadata"), dict):
            merged_meta = dict(existing.get("metadata") or {})
            for k in ("address_note", "student_note", "personal_note", "isp_name"):
                if k in payload["metadata"]:
                    val = str(payload["metadata"][k] or "").strip()
                    if val:
                        merged_meta[k] = val[:255]
                    else:
                        merged_meta.pop(k, None)
            updates["metadata"] = merged_meta
        updated = await IntegrationRepository.update_connection(connection_id, user_id, updates)
        assert updated is not None
        items = await IntegrationRepository.list_synced_items(connection_id)
        return _serialize_connection_dto(updated, items)

    @staticmethod
    async def delete_connection_with_cascade(
        connection_id: str, user_id: str, cascade_to_finance: bool = True
    ) -> Dict[str, Any]:
        """Saga ngắt kết nối 3 bước tránh lệch trạng thái giữa integration-service và finance-core-service:
        B1: đánh dấu DISCONNECTING -> B2: lưu trữ ví bên finance (lỗi thì rollback về trạng thái cũ) -> B3: xóa connection.
        """
        existing = await IntegrationRepository.get_connection(connection_id, user_id)
        if not existing:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết cần gỡ bỏ", status_code=404)

        prev_status = existing.get("status") or "ACTIVE"
        if prev_status == "DISCONNECTING":
            prev_status = "ACTIVE"
        linked_wallet_id = existing.get("linked_wallet_id")

        # B1: Chặn các thao tác đồng bộ/webhook song song trong lúc đang ngắt kết nối
        await IntegrationRepository.update_connection(connection_id, user_id, {"status": "DISCONNECTING"})

        # B2: Lưu trữ ví liên kết bên finance-core-service trước khi xóa connection
        wallet_removed = False
        if cascade_to_finance and linked_wallet_id:
            wallet_removed = await IntegrationService._cascade_delete_wallet_in_finance(linked_wallet_id, user_id)
            if not wallet_removed:
                # Rollback về trạng thái cũ để không sinh ví mồ côi
                await IntegrationRepository.update_connection(connection_id, user_id, {"status": prev_status})
                raise AppError(
                    "WALLET_UNLINK_FAILED",
                    "Không thể lưu trữ ví liên kết lúc này. Kết nối vẫn được giữ nguyên, vui lòng thử lại sau.",
                    status_code=503,
                )

        # B3: Xóa connection (ON DELETE CASCADE dọn luôn integration_synced_items)
        await IntegrationRepository.delete_connection(connection_id, user_id)

        return {
            "connection_id": connection_id,
            "linked_wallet_id": linked_wallet_id,
            "wallet_removed": wallet_removed,
        }

    @staticmethod
    async def relink_connection(
        connection_id: str, user_id: str, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Xác thực lại và làm mới token cho kết nối đang bị lỗi/NEEDS_RELINK, giữ nguyên connection_id & ví cũ."""
        payload = payload or {}
        conn = await IntegrationRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)
        if conn.get("status") == "DISCONNECTING":
            raise AppError("CONNECTION_DISCONNECTING", "Kết nối đang được gỡ bỏ, không thể kết nối lại", status_code=409)

        app_row = await IntegrationRepository.get_app(conn["app_id"])
        if not app_row or not app_row.get("is_enabled"):
            raise AppError("APP_NOT_AVAILABLE", "Ứng dụng liên kết không tồn tại hoặc đang tạm ngưng", status_code=404)

        adapter = get_adapter_for_app(app_row)
        if adapter.get_integration_status(app_row) == "COMING_SOON":
            raise AppError(
                "APP_COMING_SOON",
                f"Ứng dụng '{app_row['name']}' hiện chưa hỗ trợ kết nối tự động.",
                status_code=400,
            )

        raw_identifier = (payload.get("account_identifier") or "").strip() or conn["account_identifier"]
        raw_provider = conn.get("provider_code")
        app_secrets = vault.decrypt_dict(app_row.get("encrypted_secrets"))
        merged_input_meta = dict(conn.get("metadata") or {})
        if isinstance(payload.get("metadata"), dict):
            merged_input_meta.update(payload["metadata"])

        client = get_http_client()
        verified = await adapter.verify_on_link(
            http_client=client,
            app_record=app_row,
            provider_code=raw_provider,
            raw_identifier=raw_identifier,
            metadata=merged_input_meta,
            app_secrets=app_secrets,
        )
        norm_identifier = verified.normalized_identifier

        if norm_identifier != conn["account_identifier"]:
            dup = await IntegrationRepository.find_duplicate_connection(
                user_id=user_id,
                app_id=conn["app_id"],
                provider_code=raw_provider,
                account_identifier=norm_identifier,
            )
            if dup and dup.get("connection_id") != connection_id:
                raise AppError(
                    "DUPLICATE_CONNECTION",
                    "Tài khoản hoặc mã khách hàng này đã được liên kết trên ứng dụng này rồi",
                    status_code=409,
                )

        merged_metadata = dict(merged_input_meta)
        merged_metadata.update(verified.extra_metadata)

        conn_secrets = vault.decrypt_dict(conn.get("encrypted_credentials"))
        if isinstance(payload.get("connection_secrets"), dict):
            conn_secrets.update(payload["connection_secrets"])
        conn_secrets.update(verified.credentials_to_encrypt)
        encrypted_conn_creds = vault.encrypt_dict(conn_secrets)

        updates: Dict[str, Any] = {
            "account_identifier": norm_identifier,
            "metadata": merged_metadata,
            "encrypted_credentials": encrypted_conn_creds,
            "status": "ACTIVE",
            "last_sync_error": None,
            "consecutive_failures": 0,
        }
        if payload.get("label") is not None:
            updates["label"] = payload["label"].strip() or None

        await IntegrationRepository.update_connection(connection_id, user_id, updates)

        synced_items: List[Dict[str, Any]] = []
        try:
            sync_res = await IntegrationService.sync_connection_from_provider(
                connection_id=connection_id,
                user_id=user_id,
                initial_link_snapshot=False,
            )
            synced_items = sync_res.get("items") or []
        except Exception as exc:
            logger.warning("Post-relink sync for %s had warning: %s", connection_id, exc)
            synced_items = await IntegrationRepository.list_synced_items(connection_id)

        refreshed = await IntegrationRepository.get_connection(connection_id, user_id)
        assert refreshed is not None
        return _serialize_connection_dto(refreshed, synced_items)

    @staticmethod
    async def delete_connection_by_wallet_internal(wallet_id: str, user_id: Optional[str] = None) -> bool:
        conn = await IntegrationRepository.get_connection_by_wallet(wallet_id, user_id)
        if not conn:
            return False
        return await IntegrationRepository.delete_connection(conn["connection_id"], conn["user_id"])

    # --- EXTERNAL DATA PULL, AUTO-LEDGER INGESTION & INBOUND WEBHOOK PUSH APIS ---
    @staticmethod
    async def sync_connection_from_provider(
        connection_id: str,
        user_id: str,
        initial_link_snapshot: bool = False,
    ) -> Dict[str, Any]:
        conn = await IntegrationRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)
        if conn.get("status") == "DISCONNECTING":
            raise AppError(
                "CONNECTION_DISCONNECTING",
                "Kết nối đang được gỡ bỏ, không thể đồng bộ lúc này",
                status_code=409,
            )
        app_row = await IntegrationRepository.get_app(conn["app_id"])
        if not app_row:
            raise AppError("APP_NOT_FOUND", "Không tìm thấy cấu hình ứng dụng", status_code=404)

        adapter = get_adapter_for_app(app_row)
        if adapter.get_integration_status(app_row) == "COMING_SOON":
            raise AppError(
                "APP_COMING_SOON",
                f"Tính năng đồng bộ dữ liệu tự động cho '{app_row['name']}' hiện đang được cập nhật!",
                status_code=400,
            )

        app_secrets = vault.decrypt_dict(app_row.get("encrypted_secrets"))
        conn_creds = vault.decrypt_dict(conn.get("encrypted_credentials"))
        client = get_http_client()
        try:
            canonical_items = await adapter.pull_sync_data(
                http_client=client,
                app_record=app_row,
                connection=conn,
                app_secrets=app_secrets,
                connection_credentials=conn_creds,
            )
        except AppError as exc:
            err_code = str(exc.code or "").upper()
            needs_relink = exc.status_code in (401, 403, 404) or any(
                token in err_code for token in ("NOT_FOUND", "AUTH_FAILED", "VERIFY_FAILED", "UNAUTHORIZED", "EXPIRED")
            )
            await IntegrationRepository.record_sync_failure(
                connection_id=connection_id,
                user_id=user_id,
                error_message=exc.message,
                needs_relink=needs_relink,
            )
            raise
        except Exception as exc:
            await IntegrationRepository.record_sync_failure(
                connection_id=connection_id,
                user_id=user_id,
                error_message="Không thể đồng bộ dữ liệu từ đối tác lúc này. Vui lòng thử lại sau.",
                needs_relink=False,
            )
            raise
        record_dicts = [it.to_record_dict() for it in canonical_items]
        upserted = await IntegrationRepository.upsert_synced_items(connection_id, record_dicts)
        stored_items = await IntegrationRepository.list_synced_items(connection_id)

        summary = await IntegrationService._process_post_sync_items(
            conn=conn,
            app_row=app_row,
            stored_items=stored_items,
            initial_link_snapshot=initial_link_snapshot,
            notify_events=(not initial_link_snapshot),
        )

        updated_conn = await IntegrationRepository.record_sync_success(connection_id, user_id)

        return {
            "connection_id": connection_id,
            "app_id": conn["app_id"],
            "status": (updated_conn or {}).get("status") or "ACTIVE",
            "last_synced_at": (updated_conn or {}).get("last_synced_at"),
            "last_sync_error": None,
            "consecutive_failures": 0,
            "fetched_count": upserted,
            "ledger_synced_count": summary["ledger_synced_count"],
            "matched_existing_count": summary["matched_existing_count"],
            "skipped_count": summary["skipped_count"],
            "balance_reconciled": summary["balance_reconciled"],
            "notifications_sent": summary["notifications_sent"],
            "items": stored_items,
        }

    @staticmethod
    async def _process_post_sync_items(
        conn: Dict[str, Any],
        app_row: Dict[str, Any],
        stored_items: List[Dict[str, Any]],
        initial_link_snapshot: bool = False,
        notify_events: bool = True,
    ) -> Dict[str, Any]:
        """Unified post-sync pipeline used by manual sync, cron sync, and inbound webhooks:
        - Bank/E-Wallet: ingests transactions in chronological ASC order + reconciles live balance.
        - Utility Bills: smart-matches PAID bills against existing ledger expenses, auto-records new PAID bills
          when auto_record_mode=='AUTO', and sends deduped notifications for new/due-soon unpaid bills.
        """
        user_id = conn["user_id"]
        connection_id = conn["connection_id"]
        ledger_synced_count = 0
        matched_existing_count = 0
        skipped_count = 0
        balance_reconciled = False
        notifications_sent = 0

        # 1. BANK / E-WALLET: ingest in chronological ASC order (oldest first -> INCOME before later EXPENSE)
        if conn.get("linked_wallet_id"):
            unrecorded_txs = sorted(
                [
                    it
                    for it in stored_items
                    if it.get("item_kind") == "TRANSACTION" and not it.get("ledger_transaction_id")
                ],
                key=lambda x: (str(x.get("occurred_or_due_at") or ""), str(x.get("external_item_id") or "")),
            )
            if unrecorded_txs:
                user_cats = await IntegrationService._fetch_user_categories(user_id)
                for it in unrecorded_txs:
                    raw_p = it.get("raw_payload") or {}
                    tx_type = (
                        "INCOME"
                        if str(raw_p.get("_canonical_tx_type") or it.get("item_status") or "").upper() == "INCOME"
                        else "EXPENSE"
                    )
                    cat_id = match_best_category_id(
                        categories=user_cats,
                        tx_type=tx_type,
                        text_hint=it.get("title") or "",
                        app_id=conn["app_id"],
                    )
                    provider_tag = conn.get("provider_code") or app_row["name"]
                    tx_id, is_new = await IntegrationService._ingest_ledger_transaction_in_finance(
                        user_id=user_id,
                        wallet_id=conn["linked_wallet_id"],
                        category_id=cat_id,
                        amount=Decimal(str(it["amount"])),
                        tx_type=tx_type,
                        transaction_date=_parse_iso_datetime_safe(it.get("occurred_or_due_at")),
                        note=f"[Đồng bộ {provider_tag}] {it['title']}"[:280],
                        idempotency_key=_build_sync_idempotency_key(
                            user_id,
                            conn["app_id"],
                            conn.get("provider_code"),
                            conn["account_identifier"],
                            it["external_item_id"],
                        ),
                        adjust_wallet_balance=(not initial_link_snapshot),
                    )
                    if tx_id:
                        await IntegrationRepository.set_synced_item_ledger_tx(it["item_id"], tx_id, "RECORDED")
                        it["ledger_transaction_id"] = tx_id
                        it["sync_resolution"] = "RECORDED"
                        if is_new:
                            ledger_synced_count += 1
                    else:
                        skipped_count += 1

            # Reconcile live bank balance on subsequent syncs so wallet stays 100% matched with bank
            if not initial_link_snapshot:
                live_bal = None
                for it in stored_items:
                    raw_p = it.get("raw_payload") or {}
                    if raw_p.get("_account_live_balance") is not None:
                        live_bal = Decimal(str(raw_p["_account_live_balance"]))
                        break
                if live_bal is not None:
                    balance_reconciled = await IntegrationService._reconcile_wallet_balance_in_finance(
                        wallet_id=conn["linked_wallet_id"],
                        user_id=user_id,
                        actual_balance=live_bal,
                        note=f"Đối chiếu số dư thực tế từ {conn.get('provider_code') or app_row['name']}",
                    )

        # 2. UTILITY BILLS: smart-match existing expenses, auto-record new PAID bills, and send bill reminders
        user_cats_cache: Optional[List[Dict[str, Any]]] = None
        for it in stored_items:
            if it.get("item_kind") != "BILL":
                continue
            status_u = str(it.get("item_status") or "").upper()
            resolution = str(it.get("sync_resolution") or "PENDING").upper()
            notified = str(it.get("notified_state") or "")

            if status_u != "PAID":
                if notify_events:
                    days_left = _days_until_due(it.get("occurred_or_due_at"))
                    if days_left is not None and 0 <= days_left <= 3 and notified != "DUE_SOON":
                        ok = await IntegrationService._notify_user(
                            user_id=user_id,
                            title=f"Sắp đến hạn: {app_row['name']}",
                            content=f"{it['title']} ({_fmt_vnd_short(it['amount'])}) sẽ đến hạn sau {days_left} ngày.",
                        )
                        if ok:
                            await IntegrationRepository.set_synced_item_notified(it["item_id"], "DUE_SOON")
                            it["notified_state"] = "DUE_SOON"
                            notifications_sent += 1
                    elif not notified:
                        ok = await IntegrationService._notify_user(
                            user_id=user_id,
                            title=f"Hóa đơn mới từ {app_row['name']}",
                            content=f"{it['title']} — số tiền {_fmt_vnd_short(it['amount'])} đang chờ thanh toán.",
                        )
                        if ok:
                            await IntegrationRepository.set_synced_item_notified(it["item_id"], "NEW_UNPAID")
                            it["notified_state"] = "NEW_UNPAID"
                            notifications_sent += 1
                continue

            # PAID bill still pending resolution
            if it.get("ledger_transaction_id") or resolution != "PENDING":
                continue

            # Step 2a: Smart-match against existing bank/manual expense in Sổ thu chi (±3 days, exact amount)
            hints = [app_row["name"], conn["account_identifier"], it.get("period_label") or "", it.get("title") or ""]
            matched = await IntegrationService._find_matching_expense_in_finance(
                user_id=user_id,
                amount=Decimal(str(it["amount"])),
                reference_date=_parse_iso_datetime_safe(it.get("occurred_or_due_at")),
                hints=hints,
            )
            if matched and matched.get("transaction_id"):
                tx_id = matched["transaction_id"]
                await IntegrationRepository.set_synced_item_ledger_tx(it["item_id"], tx_id, "MATCHED_EXISTING")
                it["ledger_transaction_id"] = tx_id
                it["sync_resolution"] = "MATCHED_EXISTING"
                matched_existing_count += 1
                continue

            # Step 2b: Auto-record NEW paid bills when user enabled AUTO mode (never auto-deduct historical bills)
            is_hist = _is_item_historical(it, conn)
            if (
                str(conn.get("auto_record_mode") or "MANUAL").upper() == "AUTO"
                and not is_hist
                and not initial_link_snapshot
            ):
                if user_cats_cache is None:
                    user_cats_cache = await IntegrationService._fetch_user_categories(user_id)
                cat_id = match_best_category_id(
                    categories=user_cats_cache,
                    tx_type="EXPENSE",
                    text_hint=it.get("title") or "",
                    app_id=conn["app_id"],
                )
                tx_id, is_new = await IntegrationService._ingest_ledger_transaction_in_finance(
                    user_id=user_id,
                    wallet_id=conn.get("default_expense_wallet_id") or conn.get("linked_wallet_id"),
                    category_id=cat_id,
                    amount=Decimal(str(it["amount"])),
                    tx_type="EXPENSE",
                    transaction_date=_parse_iso_datetime_safe(it.get("occurred_or_due_at")),
                    note=f"[Tự động ghi HĐ] {it['title']}"[:280],
                    idempotency_key=_build_sync_idempotency_key(
                        user_id,
                        conn["app_id"],
                        conn.get("provider_code"),
                        conn["account_identifier"],
                        it["external_item_id"],
                    ),
                    adjust_wallet_balance=True,
                )
                if tx_id:
                    await IntegrationRepository.set_synced_item_ledger_tx(it["item_id"], tx_id, "RECORDED")
                    it["ledger_transaction_id"] = tx_id
                    it["sync_resolution"] = "RECORDED"
                    if is_new:
                        ledger_synced_count += 1
                    if notify_events and notified != "AUTO_RECORDED":
                        ok = await IntegrationService._notify_user(
                            user_id=user_id,
                            title=f"Đã tự động ghi sổ hóa đơn {app_row['name']}",
                            content=f"{it['title']} (-{_fmt_vnd_short(it['amount'])}) đã được ghi vào Sổ thu chi.",
                        )
                        if ok:
                            await IntegrationRepository.set_synced_item_notified(it["item_id"], "AUTO_RECORDED")
                            notifications_sent += 1

        return {
            "ledger_synced_count": ledger_synced_count,
            "matched_existing_count": matched_existing_count,
            "skipped_count": skipped_count,
            "balance_reconciled": balance_reconciled,
            "notifications_sent": notifications_sent,
        }

    @staticmethod
    async def record_paid_bill_to_ledger(
        connection_id: str,
        item_id: str,
        user_id: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Records a synced PAID utility/tuition bill into Sổ thu chi with smart duplicate matching
        and safe historical balance handling (defaults adjust_wallet_balance=False for pre-link bills)."""
        conn = await IntegrationRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)

        item = await IntegrationRepository.get_synced_item(connection_id, item_id)
        if not item:
            raise AppError("SYNCED_ITEM_NOT_FOUND", "Không tìm thấy khoản hóa đơn đồng bộ", status_code=404)

        if item.get("ledger_transaction_id"):
            return {
                "already_recorded": True,
                "matched_existing": item.get("sync_resolution") == "MATCHED_EXISTING",
                "ledger_transaction_id": item["ledger_transaction_id"],
                "item": item,
            }

        if item.get("item_kind") == "BILL" and str(item.get("item_status") or "").upper() != "PAID":
            raise AppError(
                "BILL_NOT_PAID_YET",
                "Hóa đơn này đang ở trạng thái CHƯA THANH TOÁN ở nhà cung cấp nên chưa hạch toán chi tiêu.",
                status_code=400,
            )

        # Smart duplicate check unless user explicitly forces a new expense
        if not payload.get("force_create"):
            hints = [conn.get("app_name") or conn["app_id"], conn["account_identifier"], item.get("period_label") or "", item.get("title") or ""]
            matched = await IntegrationService._find_matching_expense_in_finance(
                user_id=user_id,
                amount=Decimal(str(item["amount"])),
                reference_date=_parse_iso_datetime_safe(item.get("occurred_or_due_at")),
                hints=hints,
            )
            if matched and matched.get("transaction_id"):
                tx_id = matched["transaction_id"]
                await IntegrationRepository.set_synced_item_ledger_tx(item_id, tx_id, "MATCHED_EXISTING")
                item["ledger_transaction_id"] = tx_id
                item["sync_resolution"] = "MATCHED_EXISTING"
                return {
                    "already_recorded": False,
                    "matched_existing": True,
                    "matched_transaction": matched,
                    "ledger_transaction_id": tx_id,
                    "item": item,
                }

        cat_id = (payload.get("category_id") or "").strip() or None
        if not cat_id:
            user_cats = await IntegrationService._fetch_user_categories(user_id)
            cat_id = match_best_category_id(
                categories=user_cats,
                tx_type="EXPENSE",
                text_hint=item.get("title") or "",
                app_id=conn["app_id"],
            )

        # Historical bills default to NOT deducting current wallet balance unless user explicitly checks deduct
        is_hist = _is_item_historical(item, conn)
        adjust_balance = (
            bool(payload["adjust_wallet_balance"])
            if payload.get("adjust_wallet_balance") is not None
            else (not is_hist)
        )

        note_text = (payload.get("note") or "").strip() or f"[Đồng bộ Hóa đơn] {item['title']}"
        tx_id, is_new = await IntegrationService._ingest_ledger_transaction_in_finance(
            user_id=user_id,
            wallet_id=(payload.get("wallet_id") or "").strip() or conn.get("default_expense_wallet_id") or conn.get("linked_wallet_id"),
            category_id=cat_id,
            amount=Decimal(str(item["amount"])),
            tx_type="EXPENSE",
            transaction_date=_parse_iso_datetime_safe(item.get("occurred_or_due_at")),
            note=note_text[:280],
            idempotency_key=_build_sync_idempotency_key(
                user_id,
                conn["app_id"],
                conn.get("provider_code"),
                conn["account_identifier"],
                item["external_item_id"],
            ),
            adjust_wallet_balance=adjust_balance,
            raise_on_error=True,
        )
        assert tx_id is not None
        await IntegrationRepository.set_synced_item_ledger_tx(item_id, tx_id, "RECORDED")
        item["ledger_transaction_id"] = tx_id
        item["sync_resolution"] = "RECORDED"
        return {
            "already_recorded": not is_new,
            "matched_existing": False,
            "adjusted_wallet_balance": adjust_balance,
            "ledger_transaction_id": tx_id,
            "item": item,
        }

    @staticmethod
    async def batch_record_paid_bills(
        connection_id: str,
        user_id: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Batch-records multiple PAID bills into Sổ thu chi in one click (with smart matching & historical protection)."""
        recorded_count = 0
        matched_count = 0
        already_count = 0
        failed: List[Dict[str, Any]] = []

        for iid in payload.get("item_ids") or []:
            try:
                res = await IntegrationService.record_paid_bill_to_ledger(
                    connection_id=connection_id,
                    item_id=iid,
                    user_id=user_id,
                    payload={
                        "wallet_id": payload.get("wallet_id"),
                        "adjust_wallet_balance": payload.get("adjust_wallet_balance"),
                        "force_create": bool(payload.get("force_create", False)),
                    },
                )
                if res.get("matched_existing"):
                    matched_count += 1
                elif res.get("already_recorded"):
                    already_count += 1
                else:
                    recorded_count += 1
            except AppError as exc:
                failed.append({"item_id": iid, "error": exc.message})
            except Exception as exc:
                failed.append({"item_id": iid, "error": str(exc)})

        return {
            "recorded_count": recorded_count,
            "matched_count": matched_count,
            "already_count": already_count,
            "failed_count": len(failed),
            "failed": failed,
        }

    @staticmethod
    async def update_synced_item_resolution(
        connection_id: str,
        item_id: str,
        user_id: str,
        resolution: str,
    ) -> Dict[str, Any]:
        conn = await IntegrationRepository.get_connection(connection_id, user_id)
        if not conn:
            raise AppError("CONNECTION_NOT_FOUND", "Không tìm thấy liên kết ứng dụng", status_code=404)
        item = await IntegrationRepository.get_synced_item(connection_id, item_id)
        if not item:
            raise AppError("SYNCED_ITEM_NOT_FOUND", "Không tìm thấy khoản hóa đơn đồng bộ", status_code=404)
        if item.get("ledger_transaction_id"):
            raise AppError("ITEM_ALREADY_RECORDED", "Khoản này đã được ghi vào Sổ thu chi nên không thể bỏ qua", status_code=400)
        await IntegrationRepository.set_synced_item_resolution(item_id, resolution)
        item["sync_resolution"] = resolution
        return item

    @staticmethod
    async def sync_due_connections_batch(
        bank_interval_minutes: Optional[int] = None,
        bill_interval_minutes: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Background scheduled sync invoked by cron-worker. Silent when no new items; circuit-breaks after 3 failures."""
        bank_m = bank_interval_minutes if bank_interval_minutes is not None else settings.INTEGRATION_BANK_SYNC_MINUTES
        bill_m = bill_interval_minutes if bill_interval_minutes is not None else settings.INTEGRATION_BILL_SYNC_MINUTES
        due = await IntegrationRepository.list_due_connections_for_sync(
            bank_interval_minutes=bank_m,
            bill_interval_minutes=bill_m,
            max_failures=3,
        )
        if not due:
            return {"checked": 0, "succeeded": 0, "failed": 0, "ledger_synced": 0, "matched": 0, "notifications": 0}

        sem = asyncio.Semaphore(5)
        totals = {"checked": len(due), "succeeded": 0, "failed": 0, "ledger_synced": 0, "matched": 0, "notifications": 0}

        async def _run_one(c: Dict[str, Any]):
            async with sem:
                prev_failures = int(c.get("consecutive_failures") or 0)
                try:
                    res = await IntegrationService.sync_connection_from_provider(
                        connection_id=c["connection_id"],
                        user_id=c["user_id"],
                        initial_link_snapshot=False,
                    )
                    totals["succeeded"] += 1
                    totals["ledger_synced"] += int(res.get("ledger_synced_count") or 0)
                    totals["matched"] += int(res.get("matched_existing_count") or 0)
                    totals["notifications"] += int(res.get("notifications_sent") or 0)
                except Exception as exc:
                    totals["failed"] += 1
                    logger.warning("Scheduled sync failed for connection %s: %s", c["connection_id"], exc)
                    # Notify user ONCE when circuit breaker trips (3rd consecutive failure)
                    if prev_failures + 1 == 3:
                        await IntegrationService._notify_user(
                            user_id=c["user_id"],
                            title=f"Tạm dừng đồng bộ {c.get('app_name') or c['app_id']}",
                            content="Kết nối gặp lỗi 3 lần liên tiếp. Vui lòng mở trang Ứng dụng liên kết để kiểm tra hoặc kết nối lại.",
                        )

        await asyncio.gather(*[_run_one(c) for c in due])
        return totals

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
        total_ledger_synced = 0
        total_matched = 0
        items_to_save = payload.get("items") or []
        for c in matching_conns:
            total_upserted += await IntegrationRepository.upsert_synced_items(c["connection_id"], items_to_save)
            full_conn = await IntegrationRepository.get_connection(c["connection_id"], c["user_id"])
            stored = await IntegrationRepository.list_synced_items(c["connection_id"])
            if full_conn:
                post = await IntegrationService._process_post_sync_items(
                    conn=full_conn,
                    app_row=app_row,
                    stored_items=stored,
                    initial_link_snapshot=False,
                    notify_events=True,
                )
                total_ledger_synced += post["ledger_synced_count"]
                total_matched += post["matched_existing_count"]
                await IntegrationRepository.record_sync_success(c["connection_id"], c["user_id"])

        return {
            "app_id": app_id,
            "matched_connections": len(matching_conns),
            "upserted_items": total_upserted,
            "ledger_synced_count": total_ledger_synced,
            "matched_existing_count": total_matched,
        }

    # --- ADMIN APP MANAGEMENT ---
    @staticmethod
    async def list_admin_apps() -> Dict[str, Any]:
        apps = await IntegrationRepository.list_apps(include_disabled=True)
        return {
            "apps": [_serialize_app_admin(a) for a in apps],
            "drivers": list_registered_adapters(),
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
                "driver_key": payload.get("driver_key", "COMING_SOON_ADAPTER").strip().upper(),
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

    # --- INTER-SERVICE CALLS TO CATEGORY-SERVICE & FINANCE-CORE-SERVICE ---
    @staticmethod
    async def _fetch_user_categories(user_id: str) -> List[Dict[str, Any]]:
        client = get_http_client()
        try:
            resp = await client.get(
                f"{settings.CATEGORY_SERVICE_URL}/api/categories/internal/for-user/{user_id}",
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            if resp.status_code == 200:
                return resp.json().get("data") or []
        except Exception as exc:
            logger.warning("Could not fetch categories for user %s during sync: %s", user_id, exc)
        return []

    @staticmethod
    async def _ingest_ledger_transaction_in_finance(
        user_id: str,
        wallet_id: Optional[str],
        category_id: Optional[str],
        amount: Decimal,
        tx_type: str,
        transaction_date: Optional[str],
        note: str,
        idempotency_key: str,
        adjust_wallet_balance: bool = True,
        raise_on_error: bool = False,
    ) -> tuple[Optional[str], bool]:
        client = get_http_client()
        try:
            resp = await client.post(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/transactions/ingest-external",
                json={
                    "user_id": user_id,
                    "wallet_id": wallet_id,
                    "category_id": category_id,
                    "amount": str(amount),
                    "type": tx_type,
                    "transaction_date": transaction_date,
                    "note": note,
                    "idempotency_key": idempotency_key,
                    "adjust_wallet_balance": adjust_wallet_balance,
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=6.0,
            )
        except Exception as exc:
            logger.warning("Failed calling finance-core-service ingest-external: %s", exc)
            if raise_on_error:
                raise AppError(
                    "FINANCE_SERVICE_UNAVAILABLE",
                    "Không thể kết nối dịch vụ Sổ thu chi để ghi nhận khoản chi này",
                    status_code=503,
                ) from exc
            return None, False

        if resp.status_code == 200:
            data = resp.json().get("data") or {}
            return data.get("transaction_id"), not bool(data.get("deduplicated"))

        if raise_on_error:
            try:
                err = resp.json().get("error") or {}
                raise AppError(
                    err.get("code", "LEDGER_SYNC_FAILED"),
                    err.get("message", "Không thể ghi nhận hóa đơn vào Sổ thu chi"),
                    status_code=resp.status_code,
                )
            except AppError:
                raise
            except Exception:
                raise AppError("LEDGER_SYNC_FAILED", "Không thể ghi nhận hóa đơn vào Sổ thu chi", status_code=502)

        logger.warning("Ledger auto-sync skipped item (%s): %s", resp.status_code, resp.text[:200])
        return None, False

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

    @staticmethod
    async def _find_matching_expense_in_finance(
        user_id: str,
        amount: Decimal,
        reference_date: Optional[str],
        hints: List[str],
    ) -> Optional[Dict[str, Any]]:
        client = get_http_client()
        try:
            resp = await client.post(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/transactions/find-match",
                json={
                    "user_id": user_id,
                    "amount": str(amount),
                    "reference_date": reference_date,
                    "window_days": 3,
                    "hints": hints,
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            if resp.status_code == 200:
                return (resp.json().get("data") or {}).get("matched")
        except Exception as exc:
            logger.debug("Smart expense match lookup skipped: %s", exc)
        return None

    @staticmethod
    async def _reconcile_wallet_balance_in_finance(
        wallet_id: str,
        user_id: str,
        actual_balance: Decimal,
        note: str = "",
    ) -> bool:
        client = get_http_client()
        try:
            resp = await client.post(
                f"{settings.FINANCE_SERVICE_URL}/api/finance/internal/wallets/{wallet_id}/reconcile-balance",
                json={
                    "user_id": user_id,
                    "actual_balance": str(actual_balance),
                    "note": note,
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=5.0,
            )
            if resp.status_code == 200:
                return bool((resp.json().get("data") or {}).get("adjusted"))
        except Exception as exc:
            logger.warning("Reconcile wallet %s balance failed: %s", wallet_id, exc)
        return False

    @staticmethod
    async def _notify_user(user_id: str, title: str, content: str, notif_type: str = "REMINDER") -> bool:
        client = get_http_client()
        try:
            resp = await client.post(
                f"{settings.NOTIFICATION_SERVICE_URL}/api/notifications/internal/notify-user",
                json={
                    "user_id": user_id,
                    "type": notif_type,
                    "title": title[:160],
                    "content": content[:500],
                },
                headers={"X-Internal-Service-Key": settings.INTERNAL_SERVICE_KEY},
                timeout=4.0,
            )
            return resp.status_code == 200
        except Exception as exc:
            logger.debug("Integration notification skipped: %s", exc)
            return False
