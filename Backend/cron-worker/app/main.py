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

FINANCE_SERVICE_URL = os.getenv("FINANCE_SERVICE_URL", "http://finance-core-service:8002")
NOTIFICATION_SERVICE_URL = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8007")
INTERNAL_SERVICE_KEY = os.getenv("INTERNAL_SERVICE_KEY", "finpulse_internal_service_secret_token_2026")
HEARTBEAT_FILE = Path(os.getenv("CRON_HEARTBEAT_FILE", "/tmp/cron_heartbeat" if os.name != "nt" else os.path.join(tempfile.gettempdir(), "cron_heartbeat")))


def _touch_heartbeat():
    try:
        HEARTBEAT_FILE.parent.mkdir(parents=True, exist_ok=True)
        HEARTBEAT_FILE.write_text(datetime.datetime.now(VN_TZ).isoformat(), encoding="utf-8")
    except Exception:
        pass


async def run_recurring_transactions_job(max_retries: int = 2):
    _touch_heartbeat()
    logger.info("Executing scheduled job: check and generate due recurring transactions...")
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    f"{FINANCE_SERVICE_URL}/api/finance/internal/recurring/execute-due",
                    headers={"X-Internal-Service-Key": INTERNAL_SERVICE_KEY},
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", {})
                    logger.info(f"Recurring transactions job finished: {data.get('executed_count', 0)} transactions generated")
                    return
                logger.warning(f"Recurring transactions job returned status {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.warning(f"Could not connect to finance-core-service (attempt {attempt + 1}/{max_retries}): {e}")
        if attempt + 1 < max_retries:
            await asyncio.sleep(2.5)


async def run_daily_reminders_job():
    _touch_heartbeat()
    now_hhmm = datetime.datetime.now(VN_TZ).strftime("%H:%M")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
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


async def main():
    logger.info("Starting Automated Task Worker (Cron Job Scheduler)...")
    _touch_heartbeat()

    # Wait & retry startup execution so initial sweep succeeds even while downstream containers warm up
    await asyncio.sleep(3)
    await run_recurring_transactions_job(max_retries=5)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(run_recurring_transactions_job, "interval", minutes=2, max_instances=1, coalesce=True)
    scheduler.add_job(run_daily_reminders_job, "interval", minutes=1, max_instances=1, coalesce=True)
    scheduler.start()

    try:
        while True:
            _touch_heartbeat()
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Stopping Cron Worker...")


if __name__ == "__main__":
    asyncio.run(main())
