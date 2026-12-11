import asyncio
import datetime
import logging
import os
import tempfile
from pathlib import Path
import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] [cron-worker] %(message)s")
logger = logging.getLogger("cron-worker")


def _load_root_dotenv() -> dict:
    root_env = Path(__file__).resolve().parents[2] / ".env"
    vals = {}
    if root_env.exists():
        for raw in root_env.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = raw.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


_DOTENV = _load_root_dotenv()

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL") or _DOTENV.get("AUTH_SERVICE_URL", "http://auth-service:8001")
FINANCE_SERVICE_URL = os.getenv("FINANCE_SERVICE_URL") or _DOTENV.get("FINANCE_SERVICE_URL", "http://finance-core-service:8002")
ATTACHMENT_SERVICE_URL = os.getenv("ATTACHMENT_SERVICE_URL") or _DOTENV.get("ATTACHMENT_SERVICE_URL", "http://attachment-service:8005")
NOTIFICATION_SERVICE_URL = os.getenv("NOTIFICATION_SERVICE_URL") or _DOTENV.get("NOTIFICATION_SERVICE_URL", "http://notification-service:8007")
INTEGRATION_SERVICE_URL = os.getenv("INTEGRATION_SERVICE_URL") or _DOTENV.get("INTEGRATION_SERVICE_URL", "http://integration-service:8008")
INTEGRATION_CRON_POLL_MINUTES = int(os.getenv("INTEGRATION_CRON_POLL_MINUTES") or _DOTENV.get("INTEGRATION_CRON_POLL_MINUTES", "2"))
INTERNAL_SERVICE_KEY = os.getenv("INTERNAL_SERVICE_KEY") or _DOTENV.get("INTERNAL_SERVICE_KEY", "")

if not INTERNAL_SERVICE_KEY or len(INTERNAL_SERVICE_KEY) < 16:
    raise RuntimeError("INTERNAL_SERVICE_KEY environment variable is required (>= 16 chars) for cron-worker")

HEARTBEAT_FILE = Path(
    os.getenv(
        "CRON_HEARTBEAT_FILE",
        "/tmp/cron_heartbeat" if os.name != "nt" else os.path.join(tempfile.gettempdir(), "cron_heartbeat"),
    )
)

_http_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(12.0, connect=3.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10, keepalive_expiry=60.0),
        )
    return _http_client


def _touch_heartbeat():
    try:
        HEARTBEAT_FILE.parent.mkdir(parents=True, exist_ok=True)
        HEARTBEAT_FILE.write_text(datetime.datetime.now(VN_TZ).isoformat(), encoding="utf-8")
    except Exception as e:
        logger.debug("Could not touch cron heartbeat file: %s", e)


async def run_recurring_transactions_job(max_retries: int = 2):
    _touch_heartbeat()
    logger.info("Executing scheduled job: check and generate due recurring transactions...")
    client = get_http_client()
    for attempt in range(max_retries):
        try:
            resp = await client.post(
                f"{FINANCE_SERVICE_URL}/api/finance/internal/recurring/execute-due",
                headers={"X-Internal-Service-Key": INTERNAL_SERVICE_KEY},
            )
            if resp.status_code == 200:
                data = resp.json().get("data", {})
                logger.info(
                    f"Recurring transactions job finished: {data.get('executed_count', 0)} transactions generated"
                )
                return
            logger.warning(f"Recurring transactions job returned status {resp.status_code}")
        except Exception as e:
            logger.warning(f"Could not connect to finance-core-service (attempt {attempt + 1}/{max_retries}): {e}")
        if attempt + 1 < max_retries:
            await asyncio.sleep(2.5)


async def run_daily_reminders_job():
    _touch_heartbeat()
    now_hhmm = datetime.datetime.now(VN_TZ).strftime("%H:%M")
    client = get_http_client()
    try:
        resp = await client.post(
            f"{NOTIFICATION_SERVICE_URL}/api/notifications/internal/remind-daily/dispatch",
            params={"time_hhmm": now_hhmm},
            headers={"X-Internal-Service-Key": INTERNAL_SERVICE_KEY},
        )
        if resp.status_code == 200:
            sent = resp.json().get("data", {}).get("sent_count", 0)
            if sent > 0:
                logger.info(f"Daily reminders dispatched at {now_hhmm}: {sent} user(s)")
        else:
            logger.warning(f"Reminder dispatch returned status {resp.status_code}")
    except Exception as e:
        logger.warning(f"Could not connect to notification-service: {e}")


async def run_integration_sync_job():
    _touch_heartbeat()
    client = get_http_client()
    try:
        resp = await client.post(
            f"{INTEGRATION_SERVICE_URL}/api/integrations/internal/connections/sync-due",
            headers={"X-Internal-Service-Key": INTERNAL_SERVICE_KEY},
            timeout=30.0,
        )
        if resp.status_code == 200:
            data = resp.json().get("data", {})
            if data.get("checked", 0) > 0:
                logger.info(
                    "Integration sync job: checked=%s succeeded=%s failed=%s ledger=%s matched=%s notif=%s",
                    data.get("checked", 0),
                    data.get("succeeded", 0),
                    data.get("failed", 0),
                    data.get("ledger_synced", 0),
                    data.get("matched", 0),
                    data.get("notifications", 0),
                )
        else:
            logger.warning("Integration sync job returned status %s", resp.status_code)
    except Exception as e:
        logger.warning("Could not connect to integration-service for scheduled sync: %s", e)


async def run_housekeeping_cleanup_job():
    _touch_heartbeat()
    client = get_http_client()
    headers = {"X-Internal-Service-Key": INTERNAL_SERVICE_KEY}
    try:
        r_auth = await client.post(f"{AUTH_SERVICE_URL}/api/auth/internal/cleanup-expired", headers=headers)
        if r_auth.status_code == 200:
            logger.info(f"Auth housekeeping completed: {r_auth.json().get('data')}")
    except Exception as e:
        logger.warning(f"Auth housekeeping error: {e}")

    try:
        r_att = await client.post(f"{ATTACHMENT_SERVICE_URL}/api/attachments/internal/cleanup-orphans", headers=headers)
        if r_att.status_code == 200:
            logger.info(f"Attachment orphan housekeeping completed: {r_att.json().get('data')}")
    except Exception as e:
        logger.warning(f"Attachment housekeeping error: {e}")


async def main():
    logger.info("Starting Automated Task Worker (Cron Job Scheduler)...")
    _touch_heartbeat()

    await asyncio.sleep(3)
    await run_recurring_transactions_job(max_retries=5)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(run_recurring_transactions_job, "interval", minutes=2, max_instances=1, coalesce=True)
    scheduler.add_job(run_daily_reminders_job, "interval", minutes=1, max_instances=1, coalesce=True)
    scheduler.add_job(
        run_integration_sync_job,
        "interval",
        minutes=max(1, INTEGRATION_CRON_POLL_MINUTES),
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(run_housekeeping_cleanup_job, "interval", hours=6, max_instances=1, coalesce=True)
    scheduler.start()

    try:
        while True:
            _touch_heartbeat()
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Stopping Cron Worker...")
    finally:
        if _http_client is not None and not _http_client.is_closed:
            await _http_client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
