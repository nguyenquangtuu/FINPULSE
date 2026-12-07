import asyncio
import datetime
import re
import sys
import uuid
import httpx

GW = "http://localhost:8000"
MAIL = "http://localhost:8025"

results = []


def check(name: str, ok: bool, detail: str = ""):
    results.append((name, bool(ok), detail))
    status = "PASS" if ok else "FAIL"
    suffix = f" -> {detail}" if detail else ""
    print(f"[{status}] {name}{suffix}")


def extract_data(resp: httpx.Response):
    try:
        body = resp.json()
    except Exception:
        return None
    return body.get("data") if isinstance(body, dict) and "data" in body else body


async def fetch_latest_otp(client: httpx.AsyncClient, email: str) -> str | None:
    for _ in range(15):
        r = await client.get(f"{MAIL}/api/v1/search", params={"query": f"to:{email}"})
        msgs = r.json().get("messages", [])
        if msgs:
            msg_body = (await client.get(f"{MAIL}/api/v1/message/{msgs[0]['ID']}")).json().get("Text", "")
            m = re.search(r"\b(\d{6})\b", msg_body)
            if m:
                return m.group(1)
        await asyncio.sleep(0.3)
    return None


async def main():
    limits = httpx.Limits(max_connections=50, max_keepalive_connections=30)
    async with httpx.AsyncClient(timeout=45.0, limits=limits) as c:
        email = f"conc_{uuid.uuid4().hex[:8]}@finpulse.local"

        # ------------------------------------------------------------------
        # 1. Concurrent OTP Brute-Force Race Test (TOCTOU protection)
        # ------------------------------------------------------------------
        r = await c.post(f"{GW}/api/auth/register-request", json={"email": email, "full_name": "Concurrency Tester"})
        check("1a. Request initial registration OTP", r.status_code == 200, f"status={r.status_code}")
        first_otp = await fetch_latest_otp(c, email)
        wrong_otp = "999999" if first_otp != "999999" else "888888"

        brute_resps = await asyncio.gather(
            *[c.post(f"{GW}/api/auth/verify-otp", json={"email": email, "otp_code": wrong_otp}) for _ in range(10)]
        )
        codes = [r.json().get("error", {}).get("code") for r in brute_resps]
        invalid_cnt = codes.count("OTP_INVALID")
        max_cnt = codes.count("OTP_MAX_ATTEMPTS")
        check(
            "1b. 10 concurrent wrong OTPs strictly serialized at 3 attempts (FOR UPDATE)",
            invalid_cnt == 3 and max_cnt == 7,
            f"OTP_INVALID={invalid_cnt}, OTP_MAX_ATTEMPTS={max_cnt}",
        )

        # ------------------------------------------------------------------
        # 2. Concurrent Valid OTP Replay & Duplicate Registration Race Test
        # ------------------------------------------------------------------
        await asyncio.sleep(0.2)
        r = await c.post(f"{GW}/api/auth/register-request", json={"email": email, "full_name": "Concurrency Tester"})
        check("2a. Re-issue fresh registration OTP (invalidates previous OTP)", r.status_code == 200)
        await asyncio.sleep(0.8)
        valid_otp = await fetch_latest_otp(c, email)
        check("2b. Fetch fresh 6-digit OTP from Mailpit", bool(valid_otp), f"otp={valid_otp}")

        replay_resps = await asyncio.gather(
            *[c.post(f"{GW}/api/auth/verify-otp", json={"email": email, "otp_code": valid_otp}) for _ in range(8)]
        )
        ok_resps = [r for r in replay_resps if r.status_code == 200]
        err_500 = [r for r in replay_resps if r.status_code >= 500]
        rejected_400 = [r for r in replay_resps if r.status_code == 400]
        check(
            "2c. 8 concurrent valid OTP submissions -> exactly 1 succeeds, 7 rejected, 0 500-errors",
            len(ok_resps) == 1 and len(rejected_400) == 7 and len(err_500) == 0,
            f"200_OK={len(ok_resps)}, 400_REJECTED={len(rejected_400)}, 500_ERR={len(err_500)}",
        )

        auth_data = extract_data(ok_resps[0]) or {}
        token = auth_data.get("access_token")
        H = {"Authorization": f"Bearer {token}"}

        # ------------------------------------------------------------------
        # 3. AB-BA Deadlock Test: 20 Simultaneous Cross-Wallet Transfers
        # ------------------------------------------------------------------
        w_a_resp = await c.post(
            f"{GW}/api/finance/wallets",
            headers=H,
            json={"name": "Wallet A", "wallet_type": "BANK", "initial_balance": 10000000, "is_default": True},
        )
        w_b_resp = await c.post(
            f"{GW}/api/finance/wallets",
            headers=H,
            json={"name": "Wallet B", "wallet_type": "E_WALLET", "initial_balance": 10000000},
        )
        w_a = (extract_data(w_a_resp) or {}).get("wallet_id")
        w_b = (extract_data(w_b_resp) or {}).get("wallet_id")
        check("3a. Create Wallet A (10M) & Wallet B (10M)", bool(w_a and w_b))

        transfer_tasks = []
        for i in range(6):
            transfer_tasks.append(
                c.post(
                    f"{GW}/api/finance/transfers",
                    headers=H,
                    json={"from_wallet_id": w_a, "to_wallet_id": w_b, "amount": 100000, "note": f"A->B #{i}"},
                )
            )
            transfer_tasks.append(
                c.post(
                    f"{GW}/api/finance/transfers",
                    headers=H,
                    json={"from_wallet_id": w_b, "to_wallet_id": w_a, "amount": 75000, "note": f"B->A #{i}"},
                )
            )

        transfer_resps = await asyncio.gather(*transfer_tasks)
        transfer_ok = sum(1 for r in transfer_resps if r.status_code == 200)
        check(
            "3b. 12 simultaneous bidirectional transfers A<->B -> 12/12 succeed (0 Deadlocks)",
            transfer_ok == 12,
            f"succeeded={transfer_ok}/12",
        )

        w_list = (extract_data(await c.get(f"{GW}/api/finance/wallets", headers=H)) or {}).get("wallets", [])
        balances = {w["wallet_id"]: float(w["balance"]) for w in w_list}
        check(
            "3c. Exact ACID balance conservation after 12 concurrent transfers (0 Lost Updates)",
            balances.get(w_a) == 9850000.0 and balances.get(w_b) == 10150000.0,
            f"A={balances.get(w_a)}, B={balances.get(w_b)}, sum={balances.get(w_a, 0) + balances.get(w_b, 0)}",
        )

        # ------------------------------------------------------------------
        # 4. Concurrent Expense Burst + Idempotent Budget Alerting
        # ------------------------------------------------------------------
        cats = extract_data(await c.get(f"{GW}/api/categories?format=flat", headers=H)) or []
        exp_cat = next((x for x in cats if x["type"] == "EXPENSE"), None)
        if not exp_cat:
            exp_cat = extract_data(
                await c.post(f"{GW}/api/categories", headers=H, json={"name": "Conc Expense", "type": "EXPENSE"})
            )
        today = datetime.date.today()
        start_m = today.replace(day=1).isoformat()
        end_m = (today.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)

        b_resp = await c.post(
            f"{GW}/api/finance/budgets",
            headers=H,
            json={
                "category_id": exp_cat["category_id"],
                "amount_limit": 1000000,
                "period": "MONTH",
                "start_date": start_m,
                "end_date": end_m.isoformat(),
            },
        )
        check("4a. Create 1,000,000 VND monthly budget", b_resp.status_code == 200)

        exp_resps = await asyncio.gather(
            *[
                c.post(
                    f"{GW}/api/finance/transactions",
                    headers=H,
                    json={
                        "wallet_id": w_a,
                        "category_id": exp_cat["category_id"],
                        "amount": 120000,
                        "type": "EXPENSE",
                        "note": f"Concurrent Expense #{i}",
                    },
                )
                for i in range(10)
            ]
        )
        exp_ok = sum(1 for r in exp_resps if r.status_code == 200)
        w_list = (extract_data(await c.get(f"{GW}/api/finance/wallets", headers=H)) or {}).get("wallets", [])
        balances = {w["wallet_id"]: float(w["balance"]) for w in w_list}
        check(
            "4b. 10 concurrent expenses (10 x 120k) -> 10/10 succeed & exact Wallet A balance (8,650,000)",
            exp_ok == 10 and balances.get(w_a) == 8650000.0,
            f"succeeded={exp_ok}/10, Wallet_A={balances.get(w_a)}",
        )

        notis = extract_data(await c.get(f"{GW}/api/notifications", headers=H)) or []
        if isinstance(notis, dict):
            notis = notis.get("items", [])
        budget_notis = [n for n in notis if n.get("type") == "BUDGET_WARNING"]
        unique_titles = {n.get("title") for n in budget_notis}
        check(
            "4c. Idempotent budget alerts under 10x concurrency (at most 3 distinct milestones: 80%/90%/100%, 0 duplicates)",
            1 <= len(budget_notis) <= 3 and len(unique_titles) == len(budget_notis),
            f"budget_warnings_count={len(budget_notis)}, unique_milestones={len(unique_titles)}",
        )

        # ------------------------------------------------------------------
        # 5. Concurrent Recurring Rule Execution (FOR UPDATE SKIP LOCKED)
        # ------------------------------------------------------------------
        inc_cat = next((x for x in cats if x["type"] == "INCOME"), None)
        if not inc_cat:
            inc_cat = extract_data(
                await c.post(f"{GW}/api/categories", headers=H, json={"name": "Conc Income", "type": "INCOME"})
            )
        rec_resp = await c.post(
            f"{GW}/api/finance/recurring",
            headers=H,
            json={
                "wallet_id": w_b,
                "category_id": inc_cat["category_id"],
                "amount": 500000,
                "type": "INCOME",
                "frequency": "MONTHLY",
                "next_run_date": today.isoformat(),
                "note": "Salary Recurring Race Test",
            },
        )
        check("5a. Create due recurring rule (500,000 VND INCOME on Wallet B)", rec_resp.status_code == 200)

        rec_exec_resps = await asyncio.gather(
            *[c.post(f"{GW}/api/finance/recurring/execute-due", headers=H) for _ in range(10)]
        )
        total_executed = sum((extract_data(r) or {}).get("executed_count", 0) for r in rec_exec_resps if r.status_code == 200)
        w_list = (extract_data(await c.get(f"{GW}/api/finance/wallets", headers=H)) or {}).get("wallets", [])
        balances = {w["wallet_id"]: float(w["balance"]) for w in w_list}
        check(
            "5b. 10 concurrent recurring executions -> executed EXACTLY once (FOR UPDATE SKIP LOCKED)",
            total_executed == 1 and balances.get(w_b) == 10650000.0,
            f"total_executed={total_executed}, Wallet_B={balances.get(w_b)}",
        )

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n=== CONCURRENCY & MVCC STRESS TEST SUMMARY: {passed}/{total} PASSED ===")
    if passed != total:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
