"""
Automated Test Suite for FINPULSE Adapter Pattern, Registry, Coming-Soon Null-Object & Vietnamese Categorizer.
Tests:
1. AdapterRegistry resolution for all 7 concrete adapters + legacy driver_key backward compatibility.
2. ComingSoonStubAdapter (`COMING_SOON` status, blocks link & sync cleanly with 501 AppError).
3. Vietnamese Categorizer (`categorizer.py`): EVN/SAWACO/FPT -> Hóa đơn Điện Nước, TDTU -> Giáo dục,
   Highlands/GrabFood -> Ăn uống, Lương -> Tiền lương.
4. Graceful offline provider error handling (`PROVIDER_OFFLINE` HTTP 503 instead of crashing 500).
5. End-to-End Multi-Protocol Adapter tests against FastAPI MockProviders (:9101 EVN HMAC, :9102 SAWACO XML,
   :9103 FPT OAuth2, :9104 OpenBank & MoMo Account Token) using ASGI/HTTP transport.
"""
from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

REPO_ROOT = Path(__file__).resolve().parents[2]
INTEGRATION_DIR = REPO_ROOT / "Backend" / "integration-service"
MOCK_ROOT = REPO_ROOT / "MockProviders"
sys.path.insert(0, str(INTEGRATION_DIR))
sys.path.insert(0, str(MOCK_ROOT))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, bool(ok), detail))
    tag = "PASS" if ok else "FAIL"
    extra = f" -> {detail}" if detail and not ok else ""
    print(f"[{tag}] {name}{extra}", flush=True)


async def test_registry_and_coming_soon():
    from app.core.errors import AppError
    from app.integrations.adapters import (
        AdapterRegistry,
        get_adapter,
        get_adapter_for_app,
        list_registered_adapters,
    )

    registered = list_registered_adapters()
    keys = {r["driver_key"] for r in registered}
    expected_keys = {
        "COMING_SOON_ADAPTER",
        "EVN_HMAC_ADAPTER",
        "SAWACO_XML_ADAPTER",
        "FPT_OAUTH_ADAPTER",
        "OPENBANK_TOKEN_ADAPTER",
        "EWALLET_TOKEN_ADAPTER",
        "TDTU_TUITION_ADAPTER",
    }
    check(
        "A1 [Registry]: all 7 concrete + ComingSoon adapters registered cleanly",
        expected_keys.issubset(keys),
        f"registered={keys}",
    )

    # Legacy driver_key disambiguation
    evn_legacy = get_adapter_for_app({"app_id": "evn_electric", "driver_key": "BILLER_DRIVER"})
    sawaco_legacy = get_adapter_for_app({"app_id": "sawaco_water", "driver_key": "BILLER_DRIVER"})
    fpt_legacy = get_adapter_for_app({"app_id": "fpt_internet", "driver_key": "BILLER_DRIVER"})
    check(
        "A2 [Registry Legacy]: legacy BILLER_DRIVER disambiguates to EVN_HMAC / SAWACO_XML / FPT_OAUTH",
        evn_legacy.driver_key == "EVN_HMAC_ADAPTER"
        and sawaco_legacy.driver_key == "SAWACO_XML_ADAPTER"
        and fpt_legacy.driver_key == "FPT_OAUTH_ADAPTER",
    )

    # ComingSoon Null-Object behavior
    stub = get_adapter("UNKNOWN_FUTURE_PARTNER_DRIVER")
    check(
        "A3 [Null-Object]: unknown or unimplemented driver resolves to COMING_SOON_ADAPTER",
        stub.driver_key == "COMING_SOON_ADAPTER" and stub.get_integration_status() == "COMING_SOON",
    )

    caught_501 = False
    try:
        await stub.verify_on_link(
            http_client=None,
            app_record={"app_id": "shopeepay_wallet", "name": "Ví ShopeePay"},
            provider_code="SHOPEEPAY",
            raw_identifier="0938123456",
            metadata={},
            app_secrets={},
        )
    except AppError as exc:
        caught_501 = exc.code == "APP_COMING_SOON" and exc.status_code == 501
    check("A4 [Null-Object]: ComingSoonStubAdapter blocks direct link with friendly Vietnamese 501 AppError", caught_501)


def test_vietnamese_categorizer():
    from app.integrations.categorizer import match_best_category_id

    sample_cats = [
        {"category_id": "cat-food", "name": "Ăn uống & Nhà hàng", "type": "EXPENSE", "is_archived": False},
        {"category_id": "cat-bills", "name": "Hóa đơn Điện Nước & Internet", "type": "EXPENSE", "is_archived": False},
        {"category_id": "cat-edu", "name": "Giáo dục & Học tập", "type": "EXPENSE", "is_archived": False},
        {"category_id": "cat-shop", "name": "Đi chợ & Mua sắm", "type": "EXPENSE", "is_archived": False},
        {"category_id": "cat-salary", "name": "Tiền lương hàng tháng", "type": "INCOME", "is_archived": False},
    ]

    check(
        "A5 [Categorizer]: EVN / SAWACO / FPT bills map to Hóa đơn Điện Nước",
        match_best_category_id(sample_cats, "EXPENSE", "Tiền điện EVN kỳ 2026-12", "evn_electric") == "cat-bills"
        and match_best_category_id(sample_cats, "EXPENSE", "Thanh toan cuoc Internet FPT", "momo_wallet") == "cat-bills",
    )
    check(
        "A6 [Categorizer]: TDTU tuition maps to Giáo dục & Học tập",
        match_best_category_id(sample_cats, "EXPENSE", "Học phí TDTU HK1 2026-2027", "tdtu_tuition") == "cat-edu",
    )
    check(
        "A7 [Categorizer]: Highlands Coffee & Payroll Salary map accurately",
        match_best_category_id(sample_cats, "EXPENSE", "THANH TOAN HIGHLANDS COFFEE PHU MY HUNG") == "cat-food"
        and match_best_category_id(sample_cats, "INCOME", "CONG TY CHUYEN KHOAN LUONG THANG 12") == "cat-salary",
    )


async def test_multi_protocol_adapters_in_memory():
    import json
    import subprocess
    import time
    import urllib.error
    import urllib.request

    from app.core.errors import AppError
    from app.integrations.adapters import (
        EWalletTokenAdapter,
        EvnHmacAdapter,
        FptOAuth2Adapter,
        OpenBankTokenAdapter,
        SawacoXmlAdapter,
        TdtuTuitionAdapter,
    )

    class _SimpleResp:
        def __init__(self, status_code: int, text: str):
            self.status_code = status_code
            self.text = text

        def json(self):
            return json.loads(self.text) if self.text else {}

    class _UrllibAsyncClient:
        """Zero-dependency async HTTP client shim so Adapters can be tested live on any Python runtime."""

        async def _call(self, method: str, url: str, headers=None, json_body=None, timeout=5.0) -> _SimpleResp:
            data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
            hdrs = dict(headers or {})
            if data is not None:
                hdrs.setdefault("Content-Type", "application/json")
            req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return _SimpleResp(resp.status, resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return _SimpleResp(exc.code, exc.read().decode("utf-8", errors="replace"))

        async def get(self, url: str, headers=None, timeout=5.0, **kwargs):
            return await self._call("GET", url, headers=headers, timeout=timeout)

        async def post(self, url: str, headers=None, json=None, timeout=5.0, **kwargs):
            return await self._call("POST", url, headers=headers, json_body=json, timeout=timeout)

    client = _UrllibAsyncClient()

    # Check if MockProviders (:9101..:9104) are already listening; if not, boot run_all.py temporarily
    spawned_proc = None
    try:
        r_probe = await client.get("http://127.0.0.1:9101/health", timeout=1.5)
        mock_ready = r_probe.status_code == 200
    except Exception:
        mock_ready = False

    if not mock_ready:
        try:
            import uvicorn  # noqa: F401
            spawned_proc = subprocess.Popen(
                [sys.executable, str(MOCK_ROOT / "run_all.py")],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for _ in range(25):
                await asyncio.sleep(0.25)
                try:
                    if (await client.get("http://127.0.0.1:9104/health", timeout=1.0)).status_code == 200:
                        mock_ready = True
                        break
                except Exception:
                    pass
        except ImportError:
            pass

    if not mock_ready:
        print("[INFO] uvicorn not available to spawn MockProviders; skipping live protocol adapter tests.")
        return

    try:
        # 1. EVN HMAC-SHA256 Adapter (:9101)
        evn_adapter = EvnHmacAdapter()
        evn_record = {
            "app_id": "evn_electric",
            "name": "Điện lực EVN",
            "identifier_mask_mode": "NONE",
            "public_config": {"base_url": "http://127.0.0.1:9101"},
        }
        evn_secrets = {"agency_code": "EVN_FINPULSE", "api_secret": "evn_hmac_secret_2026"}
        prof = await evn_adapter.verify_on_link(client, evn_record, None, "pe010029384", {}, evn_secrets)
        bills = await evn_adapter.pull_sync_data(
            client, evn_record, {"account_identifier": prof.normalized_identifier}, evn_secrets, {}
        )
        check(
            "A8 [EVN HMAC Adapter]: verifies customer PE010029384 (Nguyễn Minh Quân) & pulls 2 bills",
            prof.normalized_identifier == "PE010029384"
            and "Quân" in (prof.holder_name or "")
            and len(bills) == 2
            and {b.item_status for b in bills} == {"PAID", "UNPAID"},
        )

        # 2. SAWACO API-Key + XML Adapter (:9102)
        sw_adapter = SawacoXmlAdapter()
        sw_record = {
            "app_id": "sawaco_water",
            "name": "Cấp nước SAWACO",
            "identifier_mask_mode": "NONE",
            "public_config": {"base_url": "http://127.0.0.1:9102"},
        }
        sw_secrets = {"api_token": "sawaco_static_token_2026"}
        prof = await sw_adapter.verify_on_link(client, sw_record, None, "13092837461", {}, sw_secrets)
        bills = await sw_adapter.pull_sync_data(
            client, sw_record, {"account_identifier": "13092837461"}, sw_secrets, {}
        )
        check(
            "A9 [SAWACO XML Adapter]: parses <WaterLookupResponse> XML & normalizes CHUA_THU/DA_THU -> UNPAID/PAID",
            prof.holder_name == "Nguyễn Minh Quân"
            and len(bills) == 2
            and {b.item_status for b in bills} == {"PAID", "UNPAID"},
        )

        # 3. FPT OAuth2 Bearer Adapter (:9103)
        fpt_adapter = FptOAuth2Adapter()
        fpt_record = {
            "app_id": "fpt_internet",
            "name": "Internet FPT",
            "identifier_mask_mode": "NONE",
            "public_config": {"base_url": "http://127.0.0.1:9103"},
        }
        fpt_secrets = {"client_id": "fpt_finpulse_client", "telecom_api_key": "fpt_oauth_secret_2026"}
        prof = await fpt_adapter.verify_on_link(client, fpt_record, None, "sgn829104", {}, fpt_secrets)
        invs = await fpt_adapter.pull_sync_data(
            client, fpt_record, {"account_identifier": prof.normalized_identifier}, fpt_secrets, {}
        )
        check(
            "A10 [FPT OAuth2 Adapter]: exchanges /oauth/token, caches Bearer token & pulls 2 invoices",
            prof.normalized_identifier == "SGN829104"
            and "FPT" in (prof.detail_text or "")
            and len(invs) == 2,
        )

        # 4. OpenBank & MoMo Account-Token Adapters (:9104)
        ob_adapter = OpenBankTokenAdapter()
        ew_adapter = EWalletTokenAdapter()
        ob_record = {
            "app_id": "openbanking_vn",
            "name": "OpenBanking Direct",
            "identifier_mask_mode": "LAST4",
            "public_config": {"base_url": "http://127.0.0.1:9104"},
        }
        ew_record = {
            "app_id": "momo_wallet",
            "name": "Ví MoMo",
            "identifier_mask_mode": "MIDDLE",
            "public_config": {"base_url": "http://127.0.0.1:9104"},
        }
        ob_secrets = {"client_secret": "openbank_partner_secret_2026"}
        mb_prof = await ob_adapter.verify_on_link(client, ob_record, "MB", "0987 654 321", {}, ob_secrets)
        mb_txs = await ob_adapter.pull_sync_data(
            client,
            ob_record,
            {"provider_code": "MB", "account_identifier": mb_prof.normalized_identifier},
            ob_secrets,
            mb_prof.credentials_to_encrypt,
        )
        check(
            "A11 [OpenBank Adapter]: verifies MBBank balance (18,540,000), returns account_access_token & pulls 3 txs",
            mb_prof.actual_balance == Decimal("18540000")
            and bool(mb_prof.credentials_to_encrypt.get("account_access_token"))
            and len(mb_txs) == 3,
        )

        momo_prof = await ew_adapter.verify_on_link(client, ew_record, "MOMO", "090-123-4567", {}, ob_secrets)
        momo_txs = await ew_adapter.pull_sync_data(
            client,
            ew_record,
            {"provider_code": "MOMO", "account_identifier": momo_prof.normalized_identifier},
            ob_secrets,
            momo_prof.credentials_to_encrypt,
        )
        check(
            "A12 [E-Wallet Adapter]: verifies MoMo balance (1,650,000) & pulls 2 e-wallet expenses",
            momo_prof.actual_balance == Decimal("1650000") and len(momo_txs) == 2,
        )

        # 5. Offline Provider Resilience (503 PROVIDER_OFFLINE)
        tdtu_adapter = TdtuTuitionAdapter()
        offline_record = {
            "app_id": "tdtu_tuition",
            "name": "Học phí TDTU",
            "identifier_mask_mode": "NONE",
            "public_config": {"base_url": "http://127.0.0.1:59999"},
        }
        offline_503 = False
        try:
            await tdtu_adapter.verify_on_link(client, offline_record, None, "521H0001", {}, {})
        except AppError as exc:
            offline_503 = exc.code == "PROVIDER_OFFLINE" and exc.status_code == 503
        check("A13 [Resilience]: unreachable external provider raises friendly 503 PROVIDER_OFFLINE (never 500)", offline_503)
    finally:
        if spawned_proc is not None:
            spawned_proc.terminate()
            try:
                spawned_proc.wait(timeout=3)
            except Exception:
                spawned_proc.kill()


async def test_phase1_phase2_regressions():
    """Regression tests for Phase 1 & 2:
    - A14: Account-scoped idempotency key stability across reconnects
    - A15: Disconnect Saga rollback when finance-core-service fails (zero orphan wallet)
    - A16: Disconnect Saga happy path order (DISCONNECTING -> finance archive -> delete)
    - A17: Sync state persistence (ERROR on 503, NEEDS_RELINK on 404, ACTIVE on success)
    - A18: Link -> Sync -> Disconnect -> Reconnect -> Sync produces ZERO duplicate ledger transactions
    """
    from unittest.mock import AsyncMock, patch
    from app.core.errors import AppError
    from app.integrations.adapters.base import CanonicalSyncItem
    from app.integrations.repository import IntegrationRepository
    from app.integrations.service import IntegrationService, _build_sync_idempotency_key

    # A14: Stable idempotency key (independent of connection_id)
    k1 = _build_sync_idempotency_key("u-1", "openbanking_vn", "MB", "0987654321", "TX-001")
    k2 = _build_sync_idempotency_key("u-1", "openbanking_vn", "mb", " 0987654321 ", "TX-001")
    k_other_item = _build_sync_idempotency_key("u-1", "openbanking_vn", "MB", "0987654321", "TX-002")
    k_other_user = _build_sync_idempotency_key("u-2", "openbanking_vn", "MB", "0987654321", "TX-001")
    check(
        "A14 [Idempotency Key]: stable per account+item across reconnects & isolated per user/item",
        k1 == k2 and k1 != k_other_item and k1 != k_other_user and len(k1) <= 64,
        f"k1={k1}",
    )

    # A15: Disconnect Saga rollback on finance failure
    events: list[str] = []
    fake_conn = {
        "connection_id": "conn-saga-1",
        "user_id": "u-1",
        "app_id": "openbanking_vn",
        "linked_wallet_id": "wal-1",
        "status": "ACTIVE",
    }

    async def _fake_update(cid, uid, upd):
        events.append(f"status:{upd.get('status')}")
        return {**fake_conn, **upd}

    async def _fake_delete(cid, uid):
        events.append("deleted")
        return True

    async def _fail_finance(wid, uid):
        events.append("finance_fail")
        return False

    saga_rolled_back = False
    with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=fake_conn)), \
         patch.object(IntegrationRepository, "update_connection", side_effect=_fake_update), \
         patch.object(IntegrationRepository, "delete_connection", side_effect=_fake_delete), \
         patch.object(IntegrationService, "_cascade_delete_wallet_in_finance", side_effect=_fail_finance):
        try:
            await IntegrationService.delete_connection_with_cascade("conn-saga-1", "u-1", cascade_to_finance=True)
        except AppError as exc:
            saga_rolled_back = exc.code == "WALLET_UNLINK_FAILED" and exc.status_code == 503
    check(
        "A15 [Disconnect Saga Rollback]: finance failure rolls status back to ACTIVE and keeps connection",
        saga_rolled_back and events == ["status:DISCONNECTING", "finance_fail", "status:ACTIVE"],
        f"events={events}",
    )

    # A16: Disconnect Saga happy path ordering
    events_ok: list[str] = []

    async def _fake_update_ok(cid, uid, upd):
        events_ok.append(f"status:{upd.get('status')}")
        return {**fake_conn, **upd}

    async def _ok_finance(wid, uid):
        events_ok.append("finance_ok")
        return True

    async def _fake_delete_ok(cid, uid):
        events_ok.append("deleted")
        return True

    with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=fake_conn)), \
         patch.object(IntegrationRepository, "update_connection", side_effect=_fake_update_ok), \
         patch.object(IntegrationRepository, "delete_connection", side_effect=_fake_delete_ok), \
         patch.object(IntegrationService, "_cascade_delete_wallet_in_finance", side_effect=_ok_finance):
        res_ok = await IntegrationService.delete_connection_with_cascade("conn-saga-1", "u-1", cascade_to_finance=True)
    check(
        "A16 [Disconnect Saga Ordering]: DISCONNECTING -> finance archive -> delete connection",
        res_ok["wallet_removed"] is True and events_ok == ["status:DISCONNECTING", "finance_ok", "deleted"],
        f"events={events_ok}",
    )

    # A17: Sync state persistence (503 -> ERROR, 404 -> NEEDS_RELINK)
    recorded_failures: list[tuple[str, bool]] = []

    async def _rec_fail(connection_id, user_id, error_message, needs_relink=False):
        recorded_failures.append((error_message, needs_relink))
        return None

    dummy_app = {
        "app_id": "evn_electric",
        "name": "Điện lực EVN",
        "driver_key": "EVN_HMAC_ADAPTER",
        "encrypted_secrets": None,
        "public_config": {},
    }
    dummy_conn = {
        "connection_id": "conn-err-1",
        "user_id": "u-1",
        "app_id": "evn_electric",
        "provider_code": None,
        "account_identifier": "PE010029384",
        "linked_wallet_id": None,
        "encrypted_credentials": None,
        "status": "ACTIVE",
    }

    class _ErrAdapter:
        def __init__(self, exc_to_raise):
            self._exc = exc_to_raise
            self.driver_key = "EVN_HMAC_ADAPTER"

        def get_integration_status(self, _):
            return "READY"

        async def pull_sync_data(self, **_):
            raise self._exc

    with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=dummy_conn)), \
         patch.object(IntegrationRepository, "get_app", AsyncMock(return_value=dummy_app)), \
         patch.object(IntegrationRepository, "record_sync_failure", side_effect=_rec_fail):
        with patch("app.integrations.service.get_adapter_for_app", return_value=_ErrAdapter(AppError("PROVIDER_OFFLINE", "Offline", 503))):
            try:
                await IntegrationService.sync_connection_from_provider("conn-err-1", "u-1")
            except AppError:
                pass
        with patch("app.integrations.service.get_adapter_for_app", return_value=_ErrAdapter(AppError("EVN_CUSTOMER_NOT_FOUND", "Not found", 404))):
            try:
                await IntegrationService.sync_connection_from_provider("conn-err-1", "u-1")
            except AppError:
                pass

    check(
        "A17 [Sync State Persistence]: 503 -> ERROR (needs_relink=False), 404 -> NEEDS_RELINK (needs_relink=True)",
        len(recorded_failures) == 2 and recorded_failures[0][1] is False and recorded_failures[1][1] is True,
        f"recorded={recorded_failures}",
    )

    # A18: Link -> Sync -> Disconnect -> Reconnect (new connection_id & wallet_id) -> Sync = ZERO duplicate ledger txs
    ledger_store: dict[str, str] = {}  # idempotency_key -> tx_id

    async def _fake_ingest(user_id, wallet_id, category_id, amount, tx_type, transaction_date, note, idempotency_key, **_):
        if idempotency_key in ledger_store:
            return ledger_store[idempotency_key], False
        tx_id = f"tx-{len(ledger_store) + 1}"
        ledger_store[idempotency_key] = tx_id
        return tx_id, True

    sample_items = [
        CanonicalSyncItem(external_item_id="MB-1", item_kind="TRANSACTION", title="Highlands Coffee", amount=Decimal("65000"), item_status="EXPENSE", tx_type="EXPENSE"),
        CanonicalSyncItem(external_item_id="MB-2", item_kind="TRANSACTION", title="Lương tháng 12", amount=Decimal("15000000"), item_status="INCOME", tx_type="INCOME"),
    ]

    class _OkBankAdapter:
        driver_key = "OPENBANK_TOKEN_ADAPTER"

        def get_integration_status(self, _):
            return "READY"

        async def pull_sync_data(self, **_):
            return sample_items

    bank_app = {"app_id": "openbanking_vn", "name": "OpenBanking Direct", "driver_key": "OPENBANK_TOKEN_ADAPTER", "encrypted_secrets": None, "public_config": {}}
    conn_first = {"connection_id": "conn-A", "user_id": "u-1", "app_id": "openbanking_vn", "provider_code": "MB", "account_identifier": "0987654321", "linked_wallet_id": "wal-A", "encrypted_credentials": None, "status": "ACTIVE"}
    conn_reconnect = {**conn_first, "connection_id": "conn-B", "linked_wallet_id": "wal-B"}

    def _make_stored(cid):
        return [
            {"item_id": f"{cid}-i1", "external_item_id": "MB-1", "item_kind": "TRANSACTION", "title": "Highlands Coffee", "amount": 65000.0, "item_status": "EXPENSE", "raw_payload": {"_canonical_tx_type": "EXPENSE"}, "ledger_transaction_id": None},
            {"item_id": f"{cid}-i2", "external_item_id": "MB-2", "item_kind": "TRANSACTION", "title": "Lương tháng 12", "amount": 15000000.0, "item_status": "INCOME", "raw_payload": {"_canonical_tx_type": "INCOME"}, "ledger_transaction_id": None},
        ]

    with patch.object(IntegrationRepository, "get_app", AsyncMock(return_value=bank_app)), \
         patch.object(IntegrationRepository, "upsert_synced_items", AsyncMock(return_value=2)), \
         patch.object(IntegrationRepository, "set_synced_item_ledger_tx", AsyncMock(return_value=None)), \
         patch.object(IntegrationRepository, "record_sync_success", AsyncMock(return_value={"status": "ACTIVE", "last_synced_at": "2026-12-11T22:00:00"})), \
         patch.object(IntegrationService, "_fetch_user_categories", AsyncMock(return_value=[])), \
         patch.object(IntegrationService, "_ingest_ledger_transaction_in_finance", side_effect=_fake_ingest), \
         patch("app.integrations.service.get_adapter_for_app", return_value=_OkBankAdapter()):
        with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=conn_first)), \
             patch.object(IntegrationRepository, "list_synced_items", AsyncMock(return_value=_make_stored("conn-A"))):
            r1 = await IntegrationService.sync_connection_from_provider("conn-A", "u-1")
        with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=conn_reconnect)), \
             patch.object(IntegrationRepository, "list_synced_items", AsyncMock(return_value=_make_stored("conn-B"))):
            r2 = await IntegrationService.sync_connection_from_provider("conn-B", "u-1")

    check(
        "A18 [Reconnect No-Duplicate]: Link -> Sync (2 txs) -> Disconnect -> Reconnect -> Sync adds 0 duplicates",
        len(ledger_store) == 2 and r1["ledger_synced_count"] == 2 and r2["ledger_synced_count"] == 0,
        f"ledger_size={len(ledger_store)}, r1={r1['ledger_synced_count']}, r2={r2['ledger_synced_count']}",
    )

    # A19: Chronological ASC ingestion order (oldest INCOME ingested before newer EXPENSE)
    ingest_order: list[str] = []

    async def _track_order(user_id, wallet_id, category_id, amount, tx_type, transaction_date, note, idempotency_key, **_):
        ingest_order.append(f"{tx_type}:{transaction_date}")
        return f"tx-{len(ingest_order)}", True

    desc_stored = [
        {"item_id": "i-new", "external_item_id": "T-2", "item_kind": "TRANSACTION", "title": "Chi mua sắm", "amount": 500000.0, "item_status": "EXPENSE", "occurred_or_due_at": "2026-12-05T10:00:00", "raw_payload": {"_canonical_tx_type": "EXPENSE"}, "ledger_transaction_id": None},
        {"item_id": "i-old", "external_item_id": "T-1", "item_kind": "TRANSACTION", "title": "Nhận lương", "amount": 15000000.0, "item_status": "INCOME", "occurred_or_due_at": "2026-12-01T08:00:00", "raw_payload": {"_canonical_tx_type": "INCOME"}, "ledger_transaction_id": None},
    ]
    with patch.object(IntegrationRepository, "set_synced_item_ledger_tx", AsyncMock(return_value=None)), \
         patch.object(IntegrationService, "_fetch_user_categories", AsyncMock(return_value=[])), \
         patch.object(IntegrationService, "_ingest_ledger_transaction_in_finance", side_effect=_track_order):
        await IntegrationService._process_post_sync_items(
            conn=conn_first, app_row=bank_app, stored_items=desc_stored, initial_link_snapshot=False, notify_events=False
        )
    check(
        "A19 [Chronological ASC]: oldest INCOME ingested before newer EXPENSE",
        len(ingest_order) == 2 and ingest_order[0].startswith("INCOME:2026-12-01") and ingest_order[1].startswith("EXPENSE:2026-12-05"),
        f"order={ingest_order}",
    )

    # A20: Smart Bill Match prevents double-counting when bank expense already exists
    evn_conn = {
        "connection_id": "conn-evn-1",
        "user_id": "u-1",
        "app_id": "evn_electric",
        "app_name": "Điện lực EVN",
        "provider_code": None,
        "account_identifier": "PE010029384",
        "linked_wallet_id": None,
        "default_expense_wallet_id": None,
        "sync_anchor_at": "2026-12-10T00:00:00",
        "status": "ACTIVE",
    }
    paid_bill = {
        "item_id": "bill-1",
        "external_item_id": "EVN-202612-PE010029384",
        "item_kind": "BILL",
        "title": "Tiền điện EVN kỳ 2026-12",
        "period_label": "2026-12",
        "amount": 845000.0,
        "item_status": "PAID",
        "occurred_or_due_at": "2026-12-11T09:00:00",
        "ledger_transaction_id": None,
        "sync_resolution": "PENDING",
    }
    ingest_called = False

    async def _should_not_ingest(**_):
        nonlocal ingest_called
        ingest_called = True
        return "tx-dup", True

    with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=evn_conn)), \
         patch.object(IntegrationRepository, "get_synced_item", AsyncMock(return_value=dict(paid_bill))), \
         patch.object(IntegrationRepository, "set_synced_item_ledger_tx", AsyncMock(return_value=None)), \
         patch.object(IntegrationService, "_find_matching_expense_in_finance", AsyncMock(return_value={"transaction_id": "tx-bank-845k"})), \
         patch.object(IntegrationService, "_ingest_ledger_transaction_in_finance", side_effect=_should_not_ingest):
        mres = await IntegrationService.record_paid_bill_to_ledger("conn-evn-1", "bill-1", "u-1", {})
    check(
        "A20 [Smart Bill Match]: links existing bank expense (MATCHED_EXISTING) without creating duplicate",
        mres["matched_existing"] is True and mres["ledger_transaction_id"] == "tx-bank-845k" and not ingest_called,
        f"mres={mres}",
    )

    # A21: Historical bill (paid before sync_anchor_at) defaults adjust_wallet_balance=False
    hist_bill = {**paid_bill, "item_id": "bill-old", "occurred_or_due_at": "2026-11-12T09:00:00"}
    captured_adjust: list[bool] = []

    async def _capture_adjust(**kwargs):
        captured_adjust.append(bool(kwargs.get("adjust_wallet_balance")))
        return "tx-hist-1", True

    with patch.object(IntegrationRepository, "get_connection", AsyncMock(return_value=evn_conn)), \
         patch.object(IntegrationRepository, "get_synced_item", AsyncMock(return_value=dict(hist_bill))), \
         patch.object(IntegrationRepository, "set_synced_item_ledger_tx", AsyncMock(return_value=None)), \
         patch.object(IntegrationService, "_fetch_user_categories", AsyncMock(return_value=[])), \
         patch.object(IntegrationService, "_find_matching_expense_in_finance", AsyncMock(return_value=None)), \
         patch.object(IntegrationService, "_ingest_ledger_transaction_in_finance", side_effect=_capture_adjust):
        hres = await IntegrationService.record_paid_bill_to_ledger("conn-evn-1", "bill-old", "u-1", {})
    check(
        "A21 [Historical Bill Protection]: pre-link paid bill defaults adjust_wallet_balance=False",
        captured_adjust == [False] and hres["adjusted_wallet_balance"] is False,
        f"captured={captured_adjust}",
    )


async def main():
    await test_registry_and_coming_soon()
    test_vietnamese_categorizer()
    await test_multi_protocol_adapters_in_memory()
    await test_phase1_phase2_regressions()


if __name__ == "__main__":
    asyncio.run(main())
    failed = [r for r in results if not r[1]]
    print(f"\nSummary: {len(results) - len(failed)}/{len(results)} checks PASSED.")
    sys.exit(1 if failed else 0)
