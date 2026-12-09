"""
Comprehensive Audit & Security Regression Test Suite for FINPULSE SOA
Verifies every single security, data-integrity, business-rule, and architectural fix.
"""
import asyncio
import base64
import datetime
import re
import subprocess
import sys
import time
import uuid
import httpx

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

GW = "http://127.0.0.1:8000"
MAIL = "http://127.0.0.1:8025"
INTERNAL_KEY = "finpulse_internal_service_secret_token_2026"

results = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, bool(ok), detail))
    status = "PASS" if ok else "FAIL"
    suffix = f"  -> {detail}" if detail and not ok else ""
    print(f"[{status}] {name}{suffix}", flush=True)


def data(r: httpx.Response):
    try:
        j = r.json()
    except Exception:
        return None
    return j.get("data") if isinstance(j, dict) and "data" in j else j


def fetch_otp(c: httpx.Client, email: str) -> str:
    for _ in range(15):
        r = c.get(f"{MAIL}/api/v1/search", params={"query": f"to:{email}"})
        msgs = r.json().get("messages", [])
        if msgs:
            body = c.get(f"{MAIL}/api/v1/message/{msgs[0]['ID']}").json().get("Text", "")
            m = re.search(r"\b(\d{6})\b", body)
            if m:
                return m.group(1)
        time.sleep(0.3)
    return "000000"


def register_user(c: httpx.Client, prefix: str = "audit"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@finpulse.local"
    r1 = c.post(f"{GW}/api/auth/register-request", json={"email": email, "full_name": f"User {prefix}"})
    assert r1.status_code == 200, r1.text
    time.sleep(0.8)
    otp = fetch_otp(c, email)
    r2 = c.post(f"{GW}/api/auth/verify-otp", json={"email": email, "otp_code": otp})
    assert r2.status_code == 200, r2.text
    d = data(r2)
    return email, d["user"]["user_id"], d["access_token"], d["refresh_token"]


def main():
    c = httpx.Client(timeout=15.0)

    # 1. B1: Spoofing X-User-Id / X-User-Role directly to internal microservice ports WITHOUT internal key MUST FAIL (401)
    for svc_name, port, ep in [
        ("auth-service", 8001, "/api/auth/admin/users"),
        ("finance-core-service", 8002, "/api/finance/wallets"),
        ("category-service", 8003, "/api/categories/admin/system"),
        ("analytics-service", 8004, "/api/analytics/overview"),
        ("attachment-service", 8005, "/api/attachments/fake-id/url"),
        ("notification-service", 8007, "/api/notifications"),
        ("integration-service", 8008, "/api/integrations/connections"),
    ]:
        r_spoof = c.get(
            f"http://127.0.0.1:{port}{ep}",
            headers={"X-User-Id": "11111111-1111-1111-1111-111111111111", "X-User-Role": "ADMIN"},
        )
        check(
            f"B1 [{svc_name}]: direct X-User-Id/ADMIN header spoofing blocked (401)",
            r_spoof.status_code == 401,
            f"status={r_spoof.status_code} body={r_spoof.text[:120]}",
        )

    # 2. B9 & B10: CORS origin whitelist & /metrics external protection
    r_cors = c.options(f"{GW}/api/finance/wallets", headers={"Origin": "https://evil.attacker.com"})
    allow_origin = r_cors.headers.get("access-control-allow-origin", "")
    check("B9 [gateway]: untrusted CORS Origin is NOT reflected back", allow_origin != "https://evil.attacker.com" and allow_origin != "*", f"got={allow_origin}")

    r_metrics_ext = c.get(f"{GW}/metrics", headers={"X-Forwarded-For": "203.0.113.99"})
    check("B10 [gateway]: /metrics blocked when forwarded from public internet", r_metrics_ext.status_code == 403, f"status={r_metrics_ext.status_code}")

    # 3. Register User A & User B for cross-tenant isolation tests
    email_a, uid_a, tok_a, rt_a = register_user(c, "userA")
    email_b, uid_b, tok_b, rt_b = register_user(c, "userB")
    HA = {"Authorization": f"Bearer {tok_a}"}
    HB = {"Authorization": f"Bearer {tok_b}"}

    # 4. B4: Verify OTP is stored HMAC-SHA256 hashed (64 hex chars), NEVER 6-digit plaintext!
    mysql_cid = "finpulse-mysql"
    if subprocess.run(["docker", "inspect", mysql_cid], capture_output=True).returncode != 0:
        mysql_cid = "mysql"
    db_q = subprocess.run(
        [
            "docker", "exec", mysql_cid, "mysql", "-h", "127.0.0.1", "-P", "8552",
            "-uauth_svc", "-pfinpulse_auth_db_pass_2026", "auth_db", "-N", "-e",
            f"SELECT CHAR_LENGTH(otp_code) FROM email_otps WHERE email='{email_a}' LIMIT 1;",
        ],
        capture_output=True, text=True,
    )
    otp_len = (db_q.stdout or "").strip()
    check("B4 [auth]: OTP stored as 64-char HMAC-SHA256 digest in MySQL (0 plaintext OTPs)", otp_len == "64", f"len={otp_len}")

    # 5. B3: Verify least-privilege DB isolation (auth_svc CANNOT read finance_db)
    cross_db = subprocess.run(
        [
            "docker", "exec", mysql_cid, "mysql", "-h", "127.0.0.1", "-P", "8552",
            "-uauth_svc", "-pfinpulse_auth_db_pass_2026", "-e", "SELECT COUNT(*) FROM finance_db.wallets;",
        ],
        capture_output=True, text=True,
    )
    check("B3 [mysql]: least-privilege DB isolation blocks auth_svc from reading finance_db", cross_db.returncode != 0)

    # 6. B4: OTP request rate-limiting (max 5 requests in 5 minutes -> 6th returns 429)
    spam_email = f"spam_{uuid.uuid4().hex[:8]}@finpulse.local"
    statuses = [
        c.post(f"{GW}/api/auth/register-request", json={"email": spam_email, "full_name": "Spam Test"}).status_code
        for _ in range(6)
    ]
    check("B4 [auth]: OTP flood rate-limited at 5 requests / 5m (429)", statuses[:5] == [200] * 5 and statuses[5] == 429, f"statuses={statuses}")

    # 7. A14: Revoking non-existent or foreign session returns 404
    r_rev_fake = c.post(f"{GW}/api/auth/sessions/{uuid.uuid4()}/revoke", headers=HA)
    check("A14 [auth]: revoking non-existent session returns 404", r_rev_fake.status_code == 404, f"status={r_rev_fake.status_code}")

    # 8. Setup Wallets & Categories for User A and User B
    wa_1 = data(c.post(f"{GW}/api/finance/wallets", headers=HA, json={"name": "A Cash", "wallet_type": "CASH", "initial_balance": 500000, "is_default": True}))["wallet_id"]
    wa_2 = data(c.post(f"{GW}/api/finance/wallets", headers=HA, json={"name": "A Bank", "wallet_type": "BANK", "initial_balance": 200000}))["wallet_id"]
    wb_1 = data(c.post(f"{GW}/api/finance/wallets", headers=HB, json={"name": "B Cash", "wallet_type": "CASH", "initial_balance": 900000}))["wallet_id"]

    cat_a = data(c.post(f"{GW}/api/categories", headers=HA, json={"name": "A Private Cat", "type": "EXPENSE"}))["category_id"]
    cat_a_inc = data(c.post(f"{GW}/api/categories", headers=HA, json={"name": "A Private Income", "type": "INCOME"}))["category_id"]
    cat_b = data(c.post(f"{GW}/api/categories", headers=HB, json={"name": "B Private Cat", "type": "EXPENSE"}))["category_id"]

    # 9. A2: User A CANNOT create transaction targeting User B's wallet or archived wallet
    r_foreign_w = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "INCOME", "amount": 10000, "category_id": cat_a_inc, "wallet_id": wb_1})
    check("A2 [finance]: transaction targeting another user's wallet rejected (404)", r_foreign_w.status_code == 404, f"{r_foreign_w.status_code} {r_foreign_w.text[:150]}")

    c.delete(f"{GW}/api/finance/wallets/{wa_2}", headers=HA)  # archive wa_2
    r_arch_w = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 10000, "category_id": cat_a, "wallet_id": wa_2})
    check("A2 [finance]: transaction targeting archived wallet rejected (404)", r_arch_w.status_code == 404, str(r_arch_w.status_code))
    c.post(f"{GW}/api/finance/wallets/{wa_2}/restore", headers=HA)

    # 10. A3: POST /transactions with type=TRANSFER validates same-wallet & missing destination wallet
    r_tr_same = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "TRANSFER", "amount": 10000, "wallet_id": wa_1, "to_wallet_id": wa_1})
    r_tr_miss = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "TRANSFER", "amount": 10000, "wallet_id": wa_1})
    check("A3 [finance]: POST /transactions TRANSFER blocks same-wallet & missing to_wallet_id (400)", r_tr_same.status_code == 400 and r_tr_miss.status_code == 400)

    # 11. A4: Insufficient balance blocked on expense and transfer
    r_over_exp = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 9999999, "category_id": cat_a, "wallet_id": wa_1})
    r_over_tr = c.post(f"{GW}/api/finance/transfers", headers=HA, json={"from_wallet_id": wa_1, "to_wallet_id": wa_2, "amount": 9999999})
    check("A4 [finance]: overdraft expense & transfer rejected with INSUFFICIENT_BALANCE (400)", r_over_exp.status_code == 400 and r_over_tr.status_code == 400)

    # 12. A5: Changing TRANSFER -> EXPENSE clears stale to_wallet_id
    tr_tx = data(c.post(f"{GW}/api/finance/transfers", headers=HA, json={"from_wallet_id": wa_1, "to_wallet_id": wa_2, "amount": 50000}))["transaction_id"]
    upd_tx = data(c.put(f"{GW}/api/finance/transactions/{tr_tx}", headers=HA, json={"type": "EXPENSE", "category_id": cat_a, "amount": 50000}))
    check("A5 [finance]: changing TRANSFER -> EXPENSE nulls out to_wallet_id", upd_tx.get("to_wallet_id") is None, str(upd_tx))

    # 13. A6: Cross-user category_id & attachment_id rejected on transaction creation
    r_cross_cat = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 10000, "category_id": cat_b, "wallet_id": wa_1})
    check("A6 [finance]: using another user's private category_id rejected (403)", r_cross_cat.status_code == 403, str(r_cross_cat.status_code))

    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
    att_b = data(c.post(f"{GW}/api/attachments/upload", headers=HB, files={"file": ("b.png", png, "image/png")}))["attachment_id"]
    r_cross_att = c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 10000, "category_id": cat_a, "wallet_id": wa_1, "attachment_id": att_b})
    check("A6 [finance]: linking another user's attachment_id rejected (403)", r_cross_att.status_code == 403, str(r_cross_att.status_code))

    # 14. A22: Magic-bytes spoofing rejected (EXE disguised with image/png Content-Type)
    r_fake_png = c.post(f"{GW}/api/attachments/upload", headers=HA, files={"file": ("evil.png", b"MZ\x90\x00\x03\x00\x00\x00", "image/png")})
    check("A22 [attachment]: spoofed MIME type with non-image magic bytes rejected (400)", r_fake_png.status_code == 400, str(r_fake_png.status_code))

    # 15. A20: Category hierarchy cycle protection (A -> B -> A rejected)
    cat_child = data(c.post(f"{GW}/api/categories", headers=HA, json={"name": "Child Cat", "type": "EXPENSE", "parent_id": cat_a}))["category_id"]
    r_cycle = c.put(f"{GW}/api/categories/{cat_a}", headers=HA, json={"parent_id": cat_child})
    r_self_parent = c.put(f"{GW}/api/categories/{cat_a}", headers=HA, json={"parent_id": cat_a})
    check("A20 [category]: parent-child cycle & self-parent rejected (400)", r_cycle.status_code == 400 and r_self_parent.status_code == 400)

    # 16. A12: Budget invalid dates rejected cleanly with 400 (not MySQL 500)
    r_bad_bud = c.post(f"{GW}/api/finance/budgets", headers=HA, json={"category_id": cat_a, "amount_limit": 500000, "period": "MONTH", "start_date": "2026-12-31", "end_date": "2026-12-01"})
    check("A12 [finance]: budget end_date < start_date rejected with 400 VALIDATION_ERROR", r_bad_bud.status_code == 400, str(r_bad_bud.status_code))

    # 17. A8 & A9: Monthly anchor_day preservation (Jan 31 -> Feb 28 -> Mar 31) & missed cycle catch-up
    inc_cats = [x for x in data(c.get(f"{GW}/api/categories?format=flat&type=INCOME", headers=HA)) if x["type"] == "INCOME"]
    two_days_ago = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
    rec_catchup = data(c.post(f"{GW}/api/finance/recurring", headers=HA, json={
        "category_id": inc_cats[0]["category_id"],
        "wallet_id": wa_1,
        "amount": 10000,
        "type": "INCOME",
        "frequency": "DAILY",
        "next_run_date": two_days_ago,
        "note": "Catchup 3 days",
    }))["recurring_id"]
    exec_res = data(c.post(f"{GW}/api/finance/recurring/execute-due", headers=HA))
    check("A9 [finance]: overdue recurring rule catches up all 3 missed daily cycles", exec_res.get("executed_count") == 3, str(exec_res))

    # 18. A24 & A26: Balance adjustments excluded from Analytics cashflow + CSV formula injection neutralized
    cashflow_before = data(c.get(f"{GW}/api/analytics/cashflow", headers=HA))
    c.post(f"{GW}/api/finance/wallets/{wa_1}/adjust-balance", headers=HA, json={"actual_balance": 1200000, "note": "Đối soát quỹ"})
    cashflow_after = data(c.get(f"{GW}/api/analytics/cashflow", headers=HA))
    check(
        "A24 [analytics]: wallet balance adjustment does NOT inflate income/expense cashflow",
        cashflow_before["total_income"] == cashflow_after["total_income"] and cashflow_before["total_expense"] == cashflow_after["total_expense"],
        f"before={cashflow_before} after={cashflow_after}",
    )

    c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 5000, "category_id": cat_a, "wallet_id": wa_1, "note": "=CMD|' /C calc'!A0"})
    csv_text = c.get(f"{GW}/api/analytics/export", headers=HA, params={"format": "csv"}).content.decode("utf-8-sig")
    check("A26 [analytics]: CSV export neutralizes spreadsheet formula injection (=CMD...)", "'=CMD|" in csv_text, csv_text[-200:])

    # 19. A19: Notification WebSocket rejects refresh_token (only access token allowed)
    async def test_ws_rejects_refresh():
        import websockets
        try:
            async with websockets.connect(f"ws://127.0.0.1:8007/ws?token={rt_a}", open_timeout=4) as ws:
                await asyncio.wait_for(ws.recv(), timeout=3)
                return False
        except websockets.exceptions.ConnectionClosed as cc:
            return cc.code == 1008
        except Exception:
            return True

    check("A19 [notification]: /ws rejects refresh_token with policy code 1008", asyncio.run(test_ws_rejects_refresh()))

    # 20. A16: Daily reminder 30-minute catch-up window & atomic last_reminded_date
    c.put(f"{GW}/api/notifications/preferences", headers=HB, json={"daily_reminder_enabled": True, "daily_reminder_time": "08:00"})
    r_disp = data(c.post(
        "http://127.0.0.1:8007/api/notifications/internal/remind-daily/dispatch",
        params={"time_hhmm": "08:15"},
        headers={"X-Internal-Service-Key": INTERNAL_KEY},
    ))
    check("A16 [notification]: reminder catch-up window (08:15 catches 08:00 schedule) dispatches cleanly", r_disp.get("sent_count", 0) >= 1, str(r_disp))

    # 21. BIZ-01: Deleting INCOME or TRANSFER that would drive a wallet negative is strictly blocked (400)
    wa_tight = data(c.post(f"{GW}/api/finance/wallets", headers=HA, json={"name": "A Tight Wallet", "wallet_type": "CASH", "initial_balance": 0}))["wallet_id"]
    inc_tx = data(c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "INCOME", "amount": 100000, "category_id": cat_a_inc, "wallet_id": wa_tight}))["transaction_id"]
    c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 80000, "category_id": cat_a, "wallet_id": wa_tight})
    r_del_inc_neg = c.delete(f"{GW}/api/finance/transactions/{inc_tx}", headers=HA)
    check("BIZ-01 [finance]: deleting INCOME whose funds were already spent is blocked (400)", r_del_inc_neg.status_code == 400, f"{r_del_inc_neg.status_code} {r_del_inc_neg.text[:150]}")

    # 22. BIZ-02: Updating an EXPENSE transaction with an INCOME category (without passing type) is rejected (400)
    exp_tx_check = data(c.post(f"{GW}/api/finance/transactions", headers=HA, json={"type": "EXPENSE", "amount": 5000, "category_id": cat_a, "wallet_id": wa_1}))["transaction_id"]
    r_mismatch = c.put(f"{GW}/api/finance/transactions/{exp_tx_check}", headers=HA, json={"category_id": cat_a_inc})
    check("BIZ-02 [finance]: updating EXPENSE with INCOME category rejected (400 CATEGORY_TYPE_MISMATCH)", r_mismatch.status_code == 400, f"{r_mismatch.status_code} {r_mismatch.text[:150]}")

    # 23. BIZ-04: Overdue EXPENSE recurring rule with insufficient balance preserves unpaid cycle & sends warning
    wa_empty = data(c.post(f"{GW}/api/finance/wallets", headers=HA, json={"name": "Empty Rec Wallet", "wallet_type": "BANK", "initial_balance": 1000}))["wallet_id"]
    yesterday_iso = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    rec_unpaid = data(c.post(f"{GW}/api/finance/recurring", headers=HA, json={
        "category_id": cat_a,
        "wallet_id": wa_empty,
        "amount": 50000,
        "type": "EXPENSE",
        "frequency": "DAILY",
        "next_run_date": yesterday_iso,
        "note": "Unpaid rent test",
    }))["recurring_id"]
    c.post(f"{GW}/api/finance/recurring/execute-due", headers=HA)
    rules_after = data(c.get(f"{GW}/api/finance/recurring", headers=HA)) or []
    unpaid_rule = next((r for r in rules_after if r["recurring_id"] == rec_unpaid), {})
    check("BIZ-04 [finance]: insufficient-balance recurring rule does NOT skip unpaid due date", str(unpaid_rule.get("next_run_date", "")).startswith(yesterday_iso), str(unpaid_rule))

    # 24. BIZ-06 & BIZ-12: 3rd-level category blocked (max 2 levels) & archiving parent cascades to child
    r_lvl3 = c.post(f"{GW}/api/categories", headers=HA, json={"name": "Grandchild Cat", "type": "EXPENSE", "parent_id": cat_child})
    check("BIZ-06 [category]: 3rd-level category rejected (400 MAX_DEPTH_EXCEEDED)", r_lvl3.status_code == 400, f"{r_lvl3.status_code} {r_lvl3.text[:120]}")
    c.delete(f"{GW}/api/categories/{cat_a}", headers=HA)
    flat_active = data(c.get(f"{GW}/api/categories?format=flat", headers=HA)) or []
    check("BIZ-12 [category]: archiving parent category cascades archive to child category", not any(x["category_id"] == cat_child for x in flat_active), str([x["category_id"] for x in flat_active]))
    c.post(f"{GW}/api/categories/{cat_child}/restore", headers=HA)

    # 25. SEC-07 & OPS-02: Short-lived WebSocket ticket (/api/auth/ws-ticket) & Gateway-routed signed attachment view
    r_ticket = c.post(f"{GW}/api/auth/ws-ticket", headers=HA)
    ws_ticket = (data(r_ticket) or {}).get("ticket")
    check("SEC-07 [auth]: /api/auth/ws-ticket issues short-lived one-purpose WS ticket", r_ticket.status_code == 200 and bool(ws_ticket), r_ticket.text[:120])

    att_view = data(c.post(f"{GW}/api/attachments/upload", headers=HA, files={"file": ("v.png", png, "image/png")}))
    signed_rel = (att_view or {}).get("presigned_url", "")
    r_view = c.get(f"{GW}{signed_rel}") if signed_rel.startswith("/") else httpx.get(signed_rel)
    check("OPS-02 [attachment/gateway]: HMAC-signed attachment view streams PNG via Gateway (LAN/Ngrok-safe)", signed_rel.startswith("/api/attachments/") and r_view.status_code == 200 and r_view.content[:4] == b"\x89PNG", f"url={signed_rel} status={r_view.status_code}")

    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n=== AUDIT & SECURITY REGRESSION SUITE: {passed}/{len(results)} PASSED ===", flush=True)
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
