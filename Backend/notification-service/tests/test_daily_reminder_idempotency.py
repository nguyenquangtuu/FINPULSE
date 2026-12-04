import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import aiomysql
from app.notifications.repository import NotificationRepository
from app.notifications.service import NotificationService


class FakeCursor:
    def __init__(self, existing_key):
        self.existing_key = existing_key
        self.statements = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def execute(self, query, params=()):
        self.statements.append((query, params))
        if query.lstrip().startswith("INSERT INTO notifications"):
            raise aiomysql.IntegrityError(1062, "duplicate key")

    async def fetchone(self):
        return self.existing_key


class FakeConnection:
    def __init__(self, cursor):
        self.cursor_instance = cursor

    def cursor(self, cursor_class=None):
        return self.cursor_instance


class FakePool:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    def acquire(self):
        return self


class DailyReminderIdempotencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_duplicate_dedupe_key_does_not_create_another_notification(self):
        cursor = FakeCursor({"notification_id": "already-created"})
        with patch(
            "app.notifications.repository.db_pool",
            FakePool(FakeConnection(cursor)),
        ):
            result = await NotificationRepository.create_daily_reminder_once(
                "user-1", "2026-12-04", "Reminder", "Track spending"
            )

        self.assertIsNone(result)
        self.assertEqual(len(cursor.statements), 2)
        self.assertIn("SELECT notification_id", cursor.statements[1][0])

    async def test_internal_reminder_uses_user_local_date_and_skips_duplicate_delivery(self):
        timezone_name = "Asia/Ho_Chi_Minh"
        local_date = datetime.now(timezone.utc).astimezone(
            ZoneInfo(timezone_name)
        ).date().isoformat()
        with (
            patch(
                "app.notifications.service.NotificationRepository.get_preferences",
                new=AsyncMock(return_value={"timezone": timezone_name}),
            ),
            patch(
                "app.notifications.service.NotificationRepository.create_daily_reminder_once",
                new=AsyncMock(return_value=None),
            ) as create_once,
            patch(
                "app.notifications.service.ws_manager.send_to_user",
                new=AsyncMock(),
            ) as send_to_user,
            patch(
                "app.notifications.service.send_alert_email",
                new=AsyncMock(),
            ) as send_email,
        ):
            result = await NotificationService.process_daily_reminder(
                "user-1", "Reminder", "Track your spending"
            )

        self.assertIsNone(result)
        self.assertEqual(create_once.await_args.kwargs["reminder_date"], local_date)
        send_to_user.assert_not_awaited()
        send_email.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
