from datetime import datetime, time
from zoneinfo import ZoneInfo


def due_reminder_date(now: datetime, reminder_time: str, timezone_name: str):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")

    local_now = now.astimezone(ZoneInfo(timezone_name))
    scheduled_time = time.fromisoformat(reminder_time)
    if local_now.time().replace(tzinfo=None) < scheduled_time:
        return None
    return local_now.date()
