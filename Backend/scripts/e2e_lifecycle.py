import asyncio
import re
import sys
import time
import datetime
import calendar
import uuid
import base64
import httpx
import websockets

GW = "http://localhost:8000"
MAIL = "http://localhost:8025"
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  -> {detail}" if detail and not ok else ""))


def data(r):
    try:
        j = r.json()
    except Exception:
        return None
    return j.get("data") if isinstance(j, dict) and "data" in j else j


def main():
    c = httpx.Client(timeout=15.0)
    email = f"e2e{uuid.uuid4().hex[:8]}@finpulse.local"

    # 1. Register + OTP
    r = c.post(f"{GW}/api/auth/register-request", json={"email": email, "full_name": "E2E Tester"})
    check("auth: register-request", r.status_code == 200, r.text[:200])
    time.sleep(1.5)
    msgs = c.get(f"{MAIL}/api/v1/search", params={"query": f"to:{email}"}).json().get("messages", [])
    otp = None
    if msgs:
        body = c.get(f"{MAIL}/api/v1/message/{msgs[0]['ID']}").json().get("Text", "")
        m = re.search(r"\b(\d{6})\b", body)
        otp = m.group(1) if m else None
    check("auth: OTP email delivered via SMTP", otp, f"msgs={len(msgs)}")
    r = c.post(f"{GW}/api/auth/verify-otp", json={"email": email, "otp_code": otp or "000000"})
    check("auth: verify-otp issues JWT", r.status_code == 200, r.text[:200])
    d = data(r) or {}
    token = d.get("access_token")
    rt = d.get("refresh_token")
    H = {"Authorization": f"Bearer {token}"}
    r = c.get(f"{GW}/api/auth/me", headers=H)
    check("auth: /me", r.status_code == 200 and (data(r) or {}).get("email") == email, r.text[:200])
    r = c.put(f"{GW}/api/auth/me", headers=H, json={"currency": "USD"})
    check("auth: USD currency rejected (VND-only ledger)", r.status_code in (400, 422), str(r.status_code))
    r = c.get(f"{GW}/api/finance/wallets")
    check("gateway: protected route rejects no token", r.status_code in (401, 403), str(r.status_code))
    r = c.get(f"{GW}/api/finance/internal/user-transactions", headers=H)
    check("gateway: /internal/* blocked from outside", r.status_code == 403, str(r.status_code))

    # 2. Categories (works cleanly whether category_db starts empty or has admin categories)
    r = c.get(f"{GW}/api/categories?format=flat", headers=H)
    cats = data(r) or []
    check("category: list categories succeeds", r.status_code == 200 and isinstance(cats, list), f"status={r.status_code}")
    exp = next((x for x in cats if x["type"] == "EXPENSE"), None)
    if not exp:
        r_exp = c.post(f"{GW}/api/categories", headers=H, json={"name": "Ăn uống", "type": "EXPENSE", "color": "#EF4444", "icon": "utensils"})
        exp = data(r_exp) or {}
    inc = next((x for x in cats if x["type"] == "INCOME"), None)
    if not inc:
        r_inc = c.post(f"{GW}/api/categories", headers=H, json={"name": "Tiền lương", "type": "INCOME", "color": "#10B981", "icon": "briefcase"})
        inc = data(r_inc) or {}
    r = c.post(f"{GW}/api/categories", headers=H, json={"name": "Cat E2E", "type": "EXPENSE", "color": "#123456", "icon": "folder"})
    mycat = data(r) or {}
    check("category: create personal category", r.status_code in (200, 201) and mycat.get("category_id"), r.text[:200])

    # 3. Wallets (verify auto-seeded starter cash wallet + create, adjust balance, archive, restore)
    def wallets(include_archived=False):
        r = c.get(f"{GW}/api/finance/wallets", headers=H, params={"include_archived": str(include_archived).lower()})
        wd = data(r) or {}
        return {w["wallet_id"]: w for w in wd.get("wallets", [])}

    W_init = wallets()
    check("onboarding: new USER automatically receives starter 'Ví tiền mặt' (0 VND)", len(W_init) == 1 and any(w["name"] == "Ví tiền mặt" and w["is_default"] for w in W_init.values()), str(W_init))
    r_init_prefs = c.get(f"{GW}/api/notifications/preferences", headers=H)
    check("onboarding: new USER notification preferences initialized in DB", r_init_prefs.status_code == 200 and (data(r_init_prefs) or {}).get("daily_reminder_enabled") is True, r_init_prefs.text[:150])

    r = c.post(f"{GW}/api/finance/wallets", headers=H, json={"name": "Tien mat", "wallet_type": "CASH", "initial_balance": 5000000, "is_default": True})
    w1 = (data(r) or {}).get("wallet_id")
    r = c.post(f"{GW}/api/finance/wallets", headers=H, json={"name": "Ngan hang", "wallet_type": "BANK", "initial_balance": 1000000, "account_number": "0123456789"})
    w2 = (data(r) or {}).get("wallet_id")
    check("wallet: create 2 wallets", w1 and w2, r.text[:200])
    W = wallets()
    check("wallet: initial balances", w1 in W and float(W[w1]["balance"]) == 5000000 and float(W[w2]["balance"]) == 1000000)

    # Wallet balance adjustment (reconciliation)
    r = c.post(f"{GW}/api/finance/wallets/{w2}/adjust-balance", headers=H, json={"actual_balance": 1200000, "note": "Kiem dem so du"})
    adj_data = data(r) or {}
    check("wallet: adjust-balance reconciles balance + creates ledger tx", r.status_code == 200 and float(wallets()[w2]["balance"]) == 1200000 and adj_data.get("adjustment_transaction", {}).get("amount") is not None, r.text[:250])
    # Revert w2 back to 1000000 via adjust-balance so subsequent arithmetic stays exact
    r = c.post(f"{GW}/api/finance/wallets/{w2}/adjust-balance", headers=H, json={"actual_balance": 1000000})
    check("wallet: downward adjust-balance works", r.status_code == 200 and float(wallets()[w2]["balance"]) == 1000000, r.text[:200])

    # Archive & restore wallet
    r = c.delete(f"{GW}/api/finance/wallets/{w2}", headers=H)
    check("wallet: archive wallet", r.status_code == 200 and w2 not in wallets(False), r.text[:200])
    W_all = wallets(True)
    check("wallet: include_archived lists archived wallet", w2 in W_all and W_all[w2]["status"] == "ARCHIVED", str(W_all.get(w2)))
    r = c.post(f"{GW}/api/finance/wallets/{w2}/restore", headers=H)
    check("wallet: restore archived wallet", r.status_code == 200 and w2 in wallets(False), r.text[:200])

    # 4. Transactions + wallet balance
    today = datetime.date.today()
    r = c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "INCOME", "amount": 10000000, "category_id": inc["category_id"], "wallet_id": w1, "note": "luong"})
    check("txn: create income", r.status_code in (200, 201), r.text[:200])
    check("wallet: balance += income", float(wallets()[w1]["balance"]) == 15000000, str(wallets()[w1]["balance"]))

    # 5. Budget + 2-tier threshold alert (early 80% + hard 100%) + alert reset on rollback
    start = today.replace(day=1)
    end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    r = c.post(f"{GW}/api/finance/budgets", headers=H, json={"category_id": exp["category_id"], "amount_limit": 1000000, "period": "MONTH", "start_date": str(start), "end_date": str(end)})
    bud = data(r) or {}
    check("budget: create", r.status_code in (200, 201) and bud.get("budget_id"), r.text[:200])
    r_dup_bud = c.post(f"{GW}/api/finance/budgets", headers=H, json={"category_id": exp["category_id"], "amount_limit": 2000000, "period": "MONTH", "start_date": str(start), "end_date": str(end)})
    check("budget: duplicate overlapping budget rejected (409 BUDGET_OVERLAP)", r_dup_bud.status_code == 409, str(r_dup_bud.status_code))
    r = c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "EXPENSE", "amount": 850000, "category_id": exp["category_id"], "wallet_id": w1, "note": "an uong"})
    t_exp = (data(r) or {}).get("transaction_id")
    check("txn: create expense", r.status_code in (200, 201) and t_exp, r.text[:200])
    check("wallet: balance -= expense", float(wallets()[w1]["balance"]) == 14150000, str(wallets()[w1]["balance"]))
    time.sleep(1.5)
    r = c.get(f"{GW}/api/finance/budgets", headers=H)
    bl = data(r) or []
    b = next((x for x in bl if x["budget_id"] == bud.get("budget_id")), {})
    check("budget: percentage recomputed (85%)", abs(float(b.get("percentage", 0)) - 85.0) < 0.5, str(b.get("percentage")))
    r = c.get(f"{GW}/api/notifications", headers=H)
    items = data(r) or []
    warn = [n for n in items if n.get("type") == "BUDGET_WARNING"]
    check("notification: 80% budget alert delivered", len(warn) == 1, f"warnings={len(warn)}")

    # 6. Cross 100% -> fires 2nd alert
    r2 = c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "EXPENSE", "amount": 200000, "category_id": exp["category_id"], "wallet_id": w1, "note": "vuot"})
    t_exp2 = (data(r2) or {}).get("transaction_id")
    time.sleep(1.5)
    r = c.get(f"{GW}/api/notifications", headers=H)
    warn = [n for n in (data(r) or []) if n.get("type") == "BUDGET_WARNING"]
    check("notification: 2nd alert fired on crossing 100%", len(warn) == 2, f"warnings={len(warn)}")

    # 7. Update / delete txn reconciles wallet AND resets budget_alerts markers when dropping below threshold
    r = c.put(f"{GW}/api/finance/transactions/{t_exp}", headers=H, json={"amount": 100000})
    check("txn: update amount", r.status_code == 200, r.text[:200])
    check("wallet: balance reconciled after update", float(wallets()[w1]["balance"]) == 15000000 - 100000 - 200000, str(wallets()[w1]["balance"]))
    r = c.delete(f"{GW}/api/finance/transactions/{t_exp}", headers=H)
    check("txn: delete", r.status_code == 200, r.text[:200])
    check("wallet: balance reconciled after delete", float(wallets()[w1]["balance"]) == 15000000 - 200000, str(wallets()[w1]["balance"]))

    # Now spent is only 200k (20%); crossing 80% again should re-trigger alert because marker was reconciled!
    r3 = c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "EXPENSE", "amount": 650000, "category_id": exp["category_id"], "wallet_id": w1, "note": "cham lai 85%"})
    t_exp3 = (data(r3) or {}).get("transaction_id")
    time.sleep(1.5)
    warn_after = [n for n in (data(c.get(f"{GW}/api/notifications", headers=H)) or []) if n.get("type") == "BUDGET_WARNING"]
    check("budget: alert re-triggers after erroneous expense was rolled back", len(warn_after) == 3, f"warnings={len(warn_after)}")
    c.delete(f"{GW}/api/finance/transactions/{t_exp3}", headers=H)

    # 8. Transfer create + edit
    r = c.post(f"{GW}/api/finance/transfers", headers=H, json={"from_wallet_id": w1, "to_wallet_id": w2, "amount": 500000})
    tx_tr = (data(r) or {}).get("transaction_id")
    check("transfer: between wallets", r.status_code in (200, 201) and tx_tr, r.text[:200])
    W = wallets()
    check("transfer: both balances moved", float(W[w1]["balance"]) == 15000000 - 200000 - 500000 and float(W[w2]["balance"]) == 1500000, f"{W[w1]['balance']} / {W[w2]['balance']}")
    # Edit transfer amount from 500k -> 300k
    r = c.put(f"{GW}/api/finance/transactions/{tx_tr}", headers=H, json={"type": "TRANSFER", "wallet_id": w1, "to_wallet_id": w2, "amount": 300000, "note": "sua chuyen tien"})
    W = wallets()
    check("transfer: edit transfer reconciles both source & destination wallets", r.status_code == 200 and float(W[w1]["balance"]) == 15000000 - 200000 - 300000 and float(W[w2]["balance"]) == 1300000, f"{W[w1]['balance']} / {W[w2]['balance']}")
    r = c.post(f"{GW}/api/finance/transfers", headers=H, json={"from_wallet_id": w1, "to_wallet_id": w1, "amount": 1000})
    check("transfer: same wallet rejected", r.status_code >= 400, str(r.status_code))
    r = c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "EXPENSE", "amount": 0, "wallet_id": w1})
    check("txn: amount 0 rejected (BR-04)", r.status_code >= 400, str(r.status_code))

    # 9. Recurring (create, pause/resume, execute-due)
    r = c.post(f"{GW}/api/finance/recurring", headers=H, json={"category_id": exp["category_id"], "wallet_id": w1, "amount": 50000, "type": "EXPENSE", "frequency": "DAILY", "next_run_date": str(today), "note": "dinh ky"})
    rec = data(r) or {}
    rec_id = rec.get("recurring_id")
    check("recurring: create rule", r.status_code in (200, 201) and rec_id, r.text[:300])
    r = c.put(f"{GW}/api/finance/recurring/{rec_id}", headers=H, json={"is_active": False})
    check("recurring: pause rule", r.status_code == 200 and (data(r) or {}).get("is_active") in (False, 0), r.text[:200])
    r = c.put(f"{GW}/api/finance/recurring/{rec_id}", headers=H, json={"is_active": True})
    check("recurring: resume rule", r.status_code == 200 and (data(r) or {}).get("is_active") in (True, 1), r.text[:200])
    before = float(wallets()[w1]["balance"])
    r = c.post(f"{GW}/api/finance/recurring/execute-due", headers=H)
    check("recurring: execute-due", r.status_code == 200, r.text[:200])
    check("recurring: auto transaction hits the rule's wallet", float(wallets()[w1]["balance"]) == before - 50000, f"{before} -> {wallets()[w1]['balance']}")
    rl = data(c.get(f"{GW}/api/finance/recurring", headers=H)) or []
    rr = next((x for x in rl if x.get("recurring_id") == rec_id), {})
    check("recurring: next_run_date advanced", str(rr.get("next_run_date", "")) > str(today), str(rr.get("next_run_date")))
    time.sleep(1.0)
    rec_notifs = data(c.get(f"{GW}/api/notifications", headers=H)) or []
    check("recurring: auto-execution pushes notification to wallet owner", any("Đã tự động hạch toán" in (n.get("title") or "") for n in rec_notifs))

    # Archive w2 and test recurring fallback to active default wallet w1
    r_rec_fb = c.post(f"{GW}/api/finance/recurring", headers=H, json={"category_id": exp["category_id"], "wallet_id": w2, "amount": 25000, "type": "EXPENSE", "frequency": "DAILY", "next_run_date": str(today), "note": "fallback vi luu tru"})
    rec_fb_id = (data(r_rec_fb) or {}).get("recurring_id")
    c.delete(f"{GW}/api/finance/wallets/{w2}", headers=H)
    w1_before_fb = float(wallets()[w1]["balance"])
    r_exec_fb = c.post(f"{GW}/api/finance/recurring/execute-due", headers=H)
    check("recurring: rule targeting archived wallet safely falls back to active default wallet", r_exec_fb.status_code == 200 and float(wallets()[w1]["balance"]) == w1_before_fb - 25000, f"{w1_before_fb} -> {wallets()[w1]['balance']}")
    c.post(f"{GW}/api/finance/wallets/{w2}/restore", headers=H)
    if rec_fb_id:
        c.delete(f"{GW}/api/finance/recurring/{rec_fb_id}", headers=H)

    # 10. Attachment upload + attach to transaction + detach/cleanup orphan in MinIO
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
    r = c.post(f"{GW}/api/attachments/upload", headers=H, files={"file": ("a.png", png, "image/png")})
    att1 = (data(r) or {}).get("attachment_id")
    check("attachment: upload to MinIO", r.status_code in (200, 201) and att1, r.text[:200])
    if att1:
        r = c.get(f"{GW}/api/attachments/{att1}/url", headers=H)
        url = (data(r) or {}).get("presigned_url")
        check("attachment: presigned url returned", bool(url), r.text[:200])
        if url:
            full_url = f"{GW}{url}" if url.startswith("/") else url
            g = httpx.get(full_url, timeout=10)
            check("attachment: presigned url downloadable", g.status_code == 200 and g.content[:4] == b"\x89PNG", f"status={g.status_code}")

        # Attach att1 to t_exp2, then detach (attachment_id: None) -> att1 must be cleaned up!
        r = c.put(f"{GW}/api/finance/transactions/{t_exp2}", headers=H, json={"attachment_id": att1})
        check("attachment: link attachment to transaction", r.status_code == 200 and (data(r) or {}).get("attachment_id") == att1, r.text[:200])
        r = c.put(f"{GW}/api/finance/transactions/{t_exp2}", headers=H, json={"attachment_id": None})
        check("attachment: detach attachment sets NULL on transaction", r.status_code == 200 and (data(r) or {}).get("attachment_id") is None, r.text[:200])
        r_check = c.get(f"{GW}/api/attachments/{att1}/url", headers=H)
        check("attachment: detached file cleaned up from attachment-service & MinIO", r_check.status_code == 404, str(r_check.status_code))

    # Upload att2, link to new txn, delete txn -> att2 must also be cleaned up!
    r = c.post(f"{GW}/api/attachments/upload", headers=H, files={"file": ("b.png", png, "image/png")})
    att2 = (data(r) or {}).get("attachment_id")
    r_tx_att = c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "EXPENSE", "amount": 15000, "category_id": exp["category_id"], "wallet_id": w1, "attachment_id": att2})
    tx_att_id = (data(r_tx_att) or {}).get("transaction_id")
    c.delete(f"{GW}/api/finance/transactions/{tx_att_id}", headers=H)
    r_check2 = c.get(f"{GW}/api/attachments/{att2}/url", headers=H)
    check("attachment: deleting transaction cleans up orphan MinIO attachment", r_check2.status_code == 404, str(r_check2.status_code))

    r = c.post(f"{GW}/api/attachments/upload", headers=H, files={"file": ("a.exe", b"MZ", "application/octet-stream")})
    check("attachment: invalid type rejected (BR-08)", r.status_code >= 400, str(r.status_code))

    # 11. Analytics + Personalized Category Override Sync
    c.put(f"{GW}/api/categories/{exp['category_id']}", headers=H, json={"name": "Ẩm thực E2E"})
    r_ana_ov = c.get(f"{GW}/api/analytics/overview", headers=H, params={"include_insights": "true"})
    ana_bd = (data(r_ana_ov) or {}).get("breakdown") or []
    check("analytics: breakdown reflects user's personalized category override name", r_ana_ov.status_code == 200 and any(b.get("category_name") == "Ẩm thực E2E" for b in ana_bd), str(ana_bd))
    for ep in ("cashflow", "breakdown", "trends", "insights"):
        r = c.get(f"{GW}/api/analytics/{ep}", headers=H)
        check(f"analytics: {ep}", r.status_code == 200, f"{r.status_code} {r.text[:150]}")
    for fmt in ("csv", "xlsx", "pdf"):
        r = c.get(f"{GW}/api/analytics/export", headers=H, params={"format": fmt})
        check(f"analytics: export {fmt}", r.status_code == 200 and len(r.content) > 100, f"{r.status_code} len={len(r.content)}")
        if fmt == "csv":
            check("analytics: exported CSV uses user's personalized category name", "Ẩm thực E2E" in r.content.decode("utf-8", errors="ignore"))

    # Mid-month budget creation when spending already >= threshold fires immediate alert
    c.post(f"{GW}/api/finance/transactions", headers=H, json={"type": "EXPENSE", "amount": 90000, "category_id": mycat["category_id"], "wallet_id": w1, "note": "chi truoc khi lap ngan sach"})
    warn_before_mid = len([n for n in (data(c.get(f"{GW}/api/notifications", headers=H)) or []) if n.get("type") == "BUDGET_WARNING"])
    r_mid_bud = c.post(f"{GW}/api/finance/budgets", headers=H, json={"category_id": mycat["category_id"], "amount_limit": 100000, "period": "MONTH", "start_date": str(start), "end_date": str(end)})
    time.sleep(1.5)
    warn_after_mid = len([n for n in (data(c.get(f"{GW}/api/notifications", headers=H)) or []) if n.get("type") == "BUDGET_WARNING"])
    check("budget: creating budget when already >= threshold triggers immediate alert", r_mid_bud.status_code in (200, 201) and warn_after_mid > warn_before_mid, f"{warn_before_mid} -> {warn_after_mid}")

    # 12. Notifications state
    items = data(c.get(f"{GW}/api/notifications", headers=H)) or []
    if items:
        nid = items[0]["notification_id"]
        r = c.put(f"{GW}/api/notifications/{nid}/read", headers=H)
        check("notification: mark read", r.status_code == 200, r.text[:150])
        r = c.delete(f"{GW}/api/notifications/{nid}", headers=H)
        check("notification: delete", r.status_code == 200, r.text[:150])

    # 13. Category soft delete + restore
    cid = mycat.get("category_id")
    if cid:
        r = c.delete(f"{GW}/api/categories/{cid}", headers=H)
        check("category: soft delete", r.status_code == 200, r.text[:150])
        r = c.post(f"{GW}/api/categories/{cid}/restore", headers=H)
        check("category: restore", r.status_code == 200, r.text[:150])

    # 14. Session current-device detection + real server-side logout
    r = c.get(f"{GW}/api/auth/sessions", headers={**H, "X-Refresh-Token": rt})
    ss = data(r) or []
    check("auth: list sessions marks current device (is_current=True)", r.status_code == 200 and any(s.get("is_current") for s in ss), str(ss))
    r = c.post(f"{GW}/api/auth/refresh-token", json={"refresh_token": rt})
    check("auth: refresh token works while active", r.status_code == 200, r.text[:150])

    # 15. RBAC & ADMIN Portal Lifecycle
    for admin_ep in ("/api/admin/overview", "/api/auth/admin/users", "/api/categories/admin/system", "/api/notifications/admin/broadcasts"):
        r_forbid = c.get(f"{GW}{admin_ep}", headers=H)
        check(f"rbac: regular USER blocked from {admin_ep} (403)", r_forbid.status_code == 403, str(r_forbid.status_code))

    # Login as seeded ADMIN (admin@gmail.com) via real OTP
    admin_email = "admin@gmail.com"
    r_al = c.post(f"{GW}/api/auth/login-request", json={"email": admin_email})
    check("admin: login-request", r_al.status_code == 200, r_al.text[:200])
    time.sleep(1.5)
    a_msgs = c.get(f"{MAIL}/api/v1/search", params={"query": f"to:{admin_email}"}).json().get("messages", [])
    a_otp = None
    if a_msgs:
        a_body = c.get(f"{MAIL}/api/v1/message/{a_msgs[0]['ID']}").json().get("Text", "")
        am = re.search(r"\b(\d{6})\b", a_body)
        a_otp = am.group(1) if am else None
    r_av = c.post(f"{GW}/api/auth/verify-otp", json={"email": admin_email, "otp_code": a_otp or "000000"})
    check("admin: verify-otp issues ADMIN JWT", r_av.status_code == 200 and (data(r_av) or {}).get("user", {}).get("role") == "ADMIN", r_av.text[:200])
    a_data = data(r_av) or {}
    a_token = a_data.get("access_token")
    a_rt = a_data.get("refresh_token")
    AH = {"Authorization": f"Bearer {a_token}"}

    # Admin Overview (API Composition of anonymized product adoption stats)
    r_ov = c.get(f"{GW}/api/admin/overview", headers=AH)
    ov = data(r_ov) or {}
    check(
        "admin: /api/admin/overview composes product adoption & user growth metrics",
        r_ov.status_code == 200
        and isinstance(ov.get("users", {}).get("recent_users"), list)
        and "total_transactions" in (ov.get("adoption") or {})
        and "total_system_categories" in (ov.get("categories") or {}),
        str(ov),
    )

    # Admin System Categories CRUD
    r_sc = c.get(f"{GW}/api/categories/admin/system", headers=AH)
    check("admin: list system categories tree", r_sc.status_code == 200 and isinstance(data(r_sc), list), r_sc.text[:200])
    r_new_sc = c.post(f"{GW}/api/categories", headers=AH, json={"name": "SysCat E2E", "type": "EXPENSE", "color": "#247A61", "icon": "folder", "is_system": True})
    syscat = data(r_new_sc) or {}
    syscat_id = syscat.get("category_id")
    check("admin: create global system category (user_id=NULL)", r_new_sc.status_code == 200 and syscat.get("is_system") is True, r_new_sc.text[:200])
    if syscat_id:
        r_u_cats = c.get(f"{GW}/api/categories?format=flat", headers=H)
        check("admin: newly created system category immediately visible to USER", any(x["category_id"] == syscat_id for x in (data(r_u_cats) or [])))
        r_arc_sc = c.delete(f"{GW}/api/categories/{syscat_id}", headers=AH)
        check("admin: archive global system category", r_arc_sc.status_code == 200, r_arc_sc.text[:150])
        r_res_sc = c.post(f"{GW}/api/categories/{syscat_id}/restore", headers=AH)
        check("admin: restore global system category", r_res_sc.status_code == 200, r_res_sc.text[:150])
        r_perm_inuse = c.delete(f"{GW}/api/categories/admin/{exp['category_id']}/permanent", headers=AH)
        check("admin: permanent delete BLOCKED (409) when system category has financial references", r_perm_inuse.status_code == 409, str(r_perm_inuse.status_code))
        r_perm_unused = c.delete(f"{GW}/api/categories/admin/{syscat_id}/permanent", headers=AH)
        check("admin: permanent delete SUCCEEDS (200) on unused system category", r_perm_unused.status_code == 200, r_perm_unused.text[:150])

    # Admin System Broadcast -> received by USER Notification Center -> Recalled by Admin
    bc_title = f"Bảo trì E2E {uuid.uuid4().hex[:6]}"
    r_bc = c.post(f"{GW}/api/notifications/admin/broadcast", headers=AH, json={"title": bc_title, "content": "Thông báo vận hành từ Admin Portal", "send_email": False})
    bc_id = (data(r_bc) or {}).get("broadcast_id")
    check("admin: broadcast system announcement", r_bc.status_code == 200 and (data(r_bc) or {}).get("recipient_count", 0) >= 1 and bc_id, r_bc.text[:200])
    r_bch = c.get(f"{GW}/api/notifications/admin/broadcasts", headers=AH)
    check("admin: broadcast history lists new batch", r_bch.status_code == 200 and any(b["title"] == bc_title for b in (data(r_bch) or [])), r_bch.text[:200])
    u_notifs = data(c.get(f"{GW}/api/notifications", headers=H)) or []
    check("admin: USER receives SYSTEM broadcast notification", any(n.get("type") == "SYSTEM" and n.get("title") == bc_title for n in u_notifs))
    if bc_id:
        r_rec = c.delete(f"{GW}/api/notifications/admin/broadcasts/{bc_id}", headers=AH)
        check("admin: recall system broadcast", r_rec.status_code == 200, r_rec.text[:150])
        u_notifs_after = data(c.get(f"{GW}/api/notifications", headers=H)) or []
        check("admin: recalled broadcast removed from USER Notification Center", not any(n.get("title") == bc_title for n in u_notifs_after))

    # Admin System Policies (Registration + Default Budget Threshold + Default Reminder + Max Upload MB)
    r_close_reg = c.put(
        f"{GW}/api/auth/admin/settings",
        headers=AH,
        json={
            "allow_registration": False,
            "default_alert_threshold": 70,
            "default_reminder_time": "21:35",
            "max_attachment_size_mb": 1,
        },
    )
    sys_cfg = data(r_close_reg) or {}
    check(
        "admin: update 4 system policies (registration, threshold=70, reminder=21:35, max_mb=1)",
        r_close_reg.status_code == 200
        and sys_cfg.get("allow_registration") is False
        and sys_cfg.get("default_alert_threshold") == 70
        and sys_cfg.get("max_attachment_size_mb") == 1,
        r_close_reg.text[:200],
    )
    r_blocked_reg = c.post(f"{GW}/api/auth/register-request", json={"email": f"blocked{uuid.uuid4().hex[:6]}@finpulse.local", "full_name": "Blocked User"})
    check("admin: public registration blocked (403) when closed", r_blocked_reg.status_code == 403, str(r_blocked_reg.status_code))

    # Dynamic max_attachment_size_mb enforcement (1.3 MB PNG > 1 MB limit -> 400)
    time.sleep(0.5)
    oversized_bytes = png + (b"\x00" * (1350 * 1024))
    r_over = c.post(f"{GW}/api/attachments/upload", headers=H, files={"file": ("big.png", oversized_bytes, "image/png")})
    check("policy: attachment-service enforces dynamic max_attachment_size_mb=1MB (400)", r_over.status_code == 400, r_over.text[:150])

    prov_email = f"prov{uuid.uuid4().hex[:8]}@finpulse.local"
    r_prov = c.post(f"{GW}/api/auth/admin/users", headers=AH, json={"full_name": "Provisioned Staff", "email": prov_email, "role": "USER"})
    prov_uid = (data(r_prov) or {}).get("user_id")
    check("admin: provision new user directly even while public registration closed", r_prov.status_code == 200 and prov_uid, r_prov.text[:200])
    time.sleep(1.2)
    p_msgs = c.get(f"{MAIL}/api/v1/search", params={"query": f"to:{prov_email}"}).json().get("messages", [])
    check("onboarding: admin-provisioned user receives Welcome Email via SMTP", len(p_msgs) >= 1, f"msgs={len(p_msgs)}")

    if prov_uid:
        # Verify smart daily reminder: prov_uid has 0 txns today at 21:35 -> receives 1 reminder;
        # set main e2e user reminder to 21:35 too -> main e2e user ALREADY logged txns today so skipped!
        c.put(f"{GW}/api/notifications/preferences", headers=H, json={"daily_reminder_enabled": True, "daily_reminder_time": "21:35"})
        INTERNAL_H = {"X-Internal-Service-Key": "finpulse_internal_service_secret_token_2026"}
        r_rem1 = c.post("http://localhost:8007/api/notifications/internal/remind-daily/dispatch", params={"time_hhmm": "21:35"}, headers=INTERNAL_H)
        rem1_d = data(r_rem1) or {}
        check(
            "reminder: smart daily reminder sends to idle user (1) and skips user who already logged txns today",
            r_rem1.status_code == 200 and rem1_d.get("sent_count") == 1 and rem1_d.get("skipped_logged_today", 0) >= 1,
            str(rem1_d),
        )
        r_rem2 = c.post("http://localhost:8007/api/notifications/internal/remind-daily/dispatch", params={"time_hhmm": "21:35"}, headers=INTERNAL_H)
        check("reminder: duplicate same-day reminder prevented (sent_count=0)", (data(r_rem2) or {}).get("sent_count") == 0, r_rem2.text[:150])

        # Change user email recovery flow
        new_prov_email = f"recovered{uuid.uuid4().hex[:8]}@finpulse.local"
        r_dup_em = c.put(f"{GW}/api/auth/admin/users/{prov_uid}/email", headers=AH, json={"email": email})
        check("admin: changing email to existing user's email rejected (400)", r_dup_em.status_code == 400, str(r_dup_em.status_code))
        r_ch_em = c.put(f"{GW}/api/auth/admin/users/{prov_uid}/email", headers=AH, json={"email": new_prov_email})
        check("admin: change user email for account recovery", r_ch_em.status_code == 200 and (data(r_ch_em) or {}).get("email") == new_prov_email, r_ch_em.text[:150])

        r_role = c.put(f"{GW}/api/auth/admin/users/{prov_uid}/role", headers=AH, json={"role": "ADMIN"})
        check("admin: promote user role USER -> ADMIN", r_role.status_code == 200 and (data(r_role) or {}).get("role") == "ADMIN", r_role.text[:150])
        r_del_prov = c.delete(f"{GW}/api/auth/admin/users/{prov_uid}", headers=AH)
        check("admin: verified distributed delete provisioned user", r_del_prov.status_code == 200, r_del_prov.text[:150])

    r_open_reg = c.put(
        f"{GW}/api/auth/admin/settings",
        headers=AH,
        json={
            "allow_registration": True,
            "default_alert_threshold": 80,
            "default_reminder_time": "20:00",
            "max_attachment_size_mb": 10,
        },
    )
    check("admin: restore default system policies", r_open_reg.status_code == 200 and (data(r_open_reg) or {}).get("allow_registration") is True, r_open_reg.text[:150])

    r_job = c.post(f"{GW}/api/admin/jobs/execute-recurring", headers=AH)
    check("admin: trigger global due-recurring job sweep", r_job.status_code == 200 and "executed_count" in (data(r_job) or {}), r_job.text[:150])

    # Admin User Management: self-lock forbidden, lock USER cuts Access Token in 0 seconds, distributed delete purges all 5 DBs
    admin_uid = a_data.get("user", {}).get("user_id")
    e2e_uid = d.get("user", {}).get("user_id")
    r_self = c.put(f"{GW}/api/auth/admin/users/{admin_uid}/status", headers=AH, json={"status": "LOCKED"})
    check("admin: cannot lock own admin account", r_self.status_code == 400, str(r_self.status_code))
    r_self_del = c.delete(f"{GW}/api/auth/admin/users/{admin_uid}", headers=AH)
    check("admin: cannot delete own admin account", r_self_del.status_code == 400, str(r_self_del.status_code))

    r_ul = c.get(f"{GW}/api/auth/admin/users", headers=AH, params={"keyword": email})
    found_items = (data(r_ul) or {}).get("items", [])
    check("admin: search user includes populated last_login_at", r_ul.status_code == 200 and len(found_items) == 1 and bool(found_items[0].get("last_login_at")), str(found_items))

    # Live WebSocket active termination check + Lock USER account
    async def verify_ws_revocation_on_lock():
        ws_url = f"ws://localhost:8000/ws?token={token}"
        async with websockets.connect(ws_url, open_timeout=5) as ws:
            # Lock account while WebSocket is already open!
            async with httpx.AsyncClient(timeout=10.0) as ac:
                r_lk = await ac.put(f"{GW}/api/auth/admin/users/{e2e_uid}/status", headers=AH, json={"status": "LOCKED"})
                assert r_lk.status_code == 200
            try:
                await asyncio.wait_for(ws.recv(), timeout=5.5)
                return False
            except websockets.exceptions.ConnectionClosed as cc:
                return cc.code == 1008

    ws_closed_1008 = False
    try:
        ws_closed_1008 = asyncio.run(verify_ws_revocation_on_lock())
    except Exception as ws_exc:
        print("WS lock check exc:", ws_exc)
    check("security: open WebSocket actively terminated (code=1008) within 3s when user is locked", ws_closed_1008)

    # CRITICAL 0-second Stateless JWT revocation check!
    r_existing_jwt = c.get(f"{GW}/api/finance/wallets", headers=H)
    check("security: locked USER's existing 60m Access Token blocked in 0 seconds (403)", r_existing_jwt.status_code == 403, f"{r_existing_jwt.status_code} {r_existing_jwt.text[:150]}")
    r_locked_refresh = c.post(f"{GW}/api/auth/refresh-token", json={"refresh_token": rt})
    check("admin: locked USER refresh token immediately invalidated", r_locked_refresh.status_code in (401, 403), str(r_locked_refresh.status_code))
    r_locked_login = c.post(f"{GW}/api/auth/login-request", json={"email": email})
    check("admin: locked USER blocked from requesting OTP login (403)", r_locked_login.status_code == 403, str(r_locked_login.status_code))

    r_unlock = c.put(f"{GW}/api/auth/admin/users/{e2e_uid}/status", headers=AH, json={"status": "ACTIVE"})
    check("admin: unlock USER account", r_unlock.status_code == 200 and (data(r_unlock) or {}).get("status") == "ACTIVE", r_unlock.text[:200])

    # Distributed offboarding / deletion across all 5 microservices + MinIO
    r_del_e2e = c.delete(f"{GW}/api/auth/admin/users/{e2e_uid}", headers=AH)
    check("admin: distributed DELETE user across 5 microservices + MinIO", r_del_e2e.status_code == 200, r_del_e2e.text[:200])
    r_after_del = c.get(f"{GW}/api/auth/admin/users", headers=AH, params={"keyword": email})
    check("admin: deleted user removed from directory", (data(r_after_del) or {}).get("total") == 0, r_after_del.text[:150])

    # Admin Audit Trail Verification + Date Filter + UTF-8-BOM CSV Export
    today_str = str(today)
    r_aud = c.get(f"{GW}/api/auth/admin/audit-logs", headers=AH, params={"limit": 40, "from_date": today_str, "to_date": today_str})
    aud_items = (data(r_aud) or {}).get("items", [])
    aud_types = {a.get("target_type") for a in aud_items}
    check(
        "admin: audit trail records & filters actions by date across USER, CATEGORY, BROADCAST, SYSTEM",
        r_aud.status_code == 200 and {"USER", "CATEGORY", "BROADCAST", "SYSTEM"}.issubset(aud_types),
        f"types={aud_types}",
    )
    r_aud_csv = c.get(f"{GW}/api/auth/admin/audit-logs/export", headers=AH, params={"from_date": today_str, "to_date": today_str})
    check(
        "admin: export audit trail as UTF-8-BOM CSV",
        r_aud_csv.status_code == 200
        and r_aud_csv.content.startswith(b"\xef\xbb\xbf")
        and "Thời gian,Quản trị viên,Mã thao tác" in r_aud_csv.content.decode("utf-8-sig", errors="ignore"),
        f"status={r_aud_csv.status_code} len={len(r_aud_csv.content)}",
    )

    # Verify 0-second session invalidation on ADMIN logout too!
    r_alogout = c.post(f"{GW}/api/auth/logout", json={"refresh_token": a_rt})
    check("auth: POST /api/auth/logout succeeds cleanly", r_alogout.status_code == 200, r_alogout.text[:150])
    r_after_logout = c.get(f"{GW}/api/admin/overview", headers=AH)
    check("security: logged-out Access Token blocked in 0 seconds (401)", r_after_logout.status_code == 401, str(r_after_logout.status_code))

    p = sum(1 for _, ok, _ in results if ok)
    print(f"\nRESULT: {p}/{len(results)} passed")
    sys.exit(0 if p == len(results) else 1)


if __name__ == "__main__":
    main()
