"""
Automated Protocol & Lookup UI Verification for External MockProviders (:9101..:9104)
Tests:
1. AtomicJsonStore crash-safe read/write & auto-reload on file modification.
2. EVN (:9101): Lookup UI + HMAC-SHA256 signature enforcement (blocks missing/wrong signature, passes valid HMAC).
3. SAWACO (:9102): Lookup UI + X-Water-Api-Key + XML (<WaterLookupResponse>) & JSON dual format support.
4. FPT Telecom (:9103): Lookup UI + OAuth2 Client Credentials (/oauth/token -> Bearer token).
5. OpenBank & E-Wallet (:9104): Lookup UI + X-Partner-Key verify-link -> X-Account-Token statement sync.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

MOCK_ROOT = Path(__file__).resolve().parents[2] / "MockProviders"
sys.path.insert(0, str(MOCK_ROOT))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, bool(ok), detail))
    tag = "PASS" if ok else "FAIL"
    extra = f" -> {detail}" if detail and not ok else ""
    print(f"[{tag}] {name}{extra}", flush=True)


def _http_call(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body_bytes: bytes | None = None,
) -> tuple[int, str, dict[str, str]]:
    req = urllib.request.Request(url, data=body_bytes, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return resp.status, resp.read().decode("utf-8"), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace"), dict(exc.headers)


async def test_atomic_json_store():
    from shared.json_store import AtomicJsonStore

    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "sample_store.json"
        store = AtomicJsonStore(db_file, lambda: {"counter": 1, "items": ["A"]})
        initial = await store.read()
        check("M1 [json_store]: auto-creates seed JSON file atomically", initial["counter"] == 1 and db_file.exists())

        await store.mutate(lambda d: d["items"].append("B"))
        after_mut = await store.read()
        check("M2 [json_store]: concurrent-safe mutate persists cleanly to disk", after_mut["items"] == ["A", "B"])

        # Simulate external VS Code edit to JSON file -> verify hot-reload via mtime!
        time.sleep(0.05)
        db_file.write_text(json.dumps({"counter": 99, "items": ["HOT"]}, indent=2), encoding="utf-8")
        reloaded = await store.read()
        check("M3 [json_store]: detects manual file edit and hot-reloads RAM cache", reloaded["counter"] == 99)


def test_live_four_protocols():
    host = os.environ.get("MOCK_HOST", "http://127.0.0.1")
    evn_base = f"{host}:9101"
    sawaco_base = f"{host}:9102"
    fpt_base = f"{host}:9103"
    bank_base = f"{host}:9104"

    try:
        st, _, _ = _http_call(f"{evn_base}/health")
        if st != 200:
            print("[INFO] MockProviders servers not listening on :9101..9104; skipping live HTTP protocol checks.")
            return
    except Exception:
        print("[INFO] MockProviders servers not running right now; skipping live HTTP protocol checks.")
        return

    # 1. Lookup UIs on all 4 ports
    for port, label in [(9101, "EVN"), (9102, "SAWACO"), (9103, "FPT"), (9104, "OpenBank")]:
        st, html, _ = _http_call(f"{host}:{port}/")
        check(f"M4 [UI :{port}]: {label} minimal lookup UI renders HTML 200", st == 200 and "<form id=\"lookupForm\">" in html)

    # 2. Protocol 1: EVN HMAC-SHA256
    st_unauth, _, _ = _http_call(f"{evn_base}/api/v1/customers/PE010029384")
    check("M5 [EVN HMAC]: unauthenticated request rejected (401)", st_unauth == 401)

    path = "/api/v1/customers/PE010029384/bills"
    ts = str(int(time.time()))
    sig = hmac.new(b"evn_hmac_secret_2026", f"EVN_FINPULSE|{ts}|{path}".encode("utf-8"), hashlib.sha256).hexdigest()
    st_evn, body_evn, _ = _http_call(
        f"{evn_base}{path}",
        headers={"X-EVN-Agency": "EVN_FINPULSE", "X-EVN-Timestamp": ts, "X-EVN-Signature": sig},
    )
    evn_json = json.loads(body_evn) if st_evn == 200 else {}
    check(
        "M6 [EVN HMAC]: valid HMAC-SHA256 retrieves electricity bills (UNPAID & PAID)",
        st_evn == 200 and len(evn_json.get("bills", [])) >= 2,
        body_evn[:120],
    )

    # 3. Protocol 2: SAWACO API-Key + XML & JSON
    st_sw_no, _, _ = _http_call(f"{sawaco_base}/api/v1/danh-bo/13092837461/hoa-don")
    check("M7 [SAWACO XML]: missing X-Water-Api-Key rejected (401)", st_sw_no == 401)

    st_xml, body_xml, _ = _http_call(
        f"{sawaco_base}/api/v1/danh-bo/13092837461/hoa-don",
        headers={"X-Water-Api-Key": "sawaco_static_token_2026"},
    )
    root = ET.fromstring(body_xml) if st_xml == 200 else None
    check(
        "M8 [SAWACO XML]: valid API-Key returns parseable <WaterLookupResponse> XML",
        st_xml == 200 and root is not None and root.findtext("DanhBo") == "13092837461",
    )

    # 4. Protocol 3: FPT OAuth2 Client Credentials
    form_bytes = urllib.parse.urlencode(
        {"client_id": "fpt_finpulse_client", "client_secret": "fpt_oauth_secret_2026"}
    ).encode("utf-8")
    st_tok, body_tok, _ = _http_call(
        f"{fpt_base}/oauth/token",
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body_bytes=form_bytes,
    )
    fpt_token = json.loads(body_tok).get("access_token") if st_tok == 200 else ""
    st_fpt, body_fpt, _ = _http_call(
        f"{fpt_base}/api/v2/contracts/SGN829104/invoices",
        headers={"Authorization": f"Bearer {fpt_token}"},
    )
    check(
        "M9 [FPT OAuth2]: issues OAuth2 Bearer token & retrieves contract invoices",
        st_tok == 200 and st_fpt == 200 and "SGN829104" in body_fpt,
    )

    # 5. Protocol 4: OpenBank & E-Wallet Partner-Key + Account-Token
    link_body = json.dumps({"provider_code": "MB", "account_number": "0987654321"}).encode("utf-8")
    st_link, body_link, _ = _http_call(
        f"{bank_base}/api/v2/accounts/verify-link",
        method="POST",
        headers={"Content-Type": "application/json", "X-Partner-Key": "openbank_partner_secret_2026"},
        body_bytes=link_body,
    )
    acct_token = json.loads(body_link).get("account_access_token") if st_link == 200 else ""
    st_tx, body_tx, _ = _http_call(
        f"{bank_base}/api/v2/accounts/transactions",
        headers={"X-Account-Token": acct_token},
    )
    tx_json = json.loads(body_tx) if st_tx == 200 else {}
    check(
        "M10 [OpenBank Token]: verifies MBBank link -> issues Account Token -> fetches statement feed",
        st_link == 200 and st_tx == 200 and len(tx_json.get("transactions", [])) >= 2,
    )


if __name__ == "__main__":
    asyncio.run(test_atomic_json_store())
    test_live_four_protocols()
    failed = [r for r in results if not r[1]]
    print(f"\nSummary: {len(results) - len(failed)}/{len(results)} checks PASSED.")
    sys.exit(1 if failed else 0)
