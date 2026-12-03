import unittest
from datetime import datetime, timezone

from app.notifications.scheduling import due_reminder_date


class DailyReminderSchedulingTests(unittest.TestCase):
    def test_waits_until_configured_local_time(self):
        before_schedule = datetime(2026, 12, 3, 12, 59, tzinfo=timezone.utc)
        after_schedule = datetime(2026, 12, 3, 13, 0, tzinfo=timezone.utc)

        self.assertIsNone(
            due_reminder_date(before_schedule, "20:00", "Asia/Ho_Chi_Minh")
        )
        self.assertEqual(
            due_reminder_date(after_schedule, "20:00", "Asia/Ho_Chi_Minh").isoformat(),
            "2026-12-03",
        )

    def test_calculates_date_in_each_users_timezone(self):
        now = datetime(2026, 12, 3, 23, 30, tzinfo=timezone.utc)

        self.assertEqual(
            due_reminder_date(now, "06:00", "Asia/Ho_Chi_Minh").isoformat(),
            "2026-12-04",
        )
        self.assertIsNone(due_reminder_date(now, "20:00", "America/New_York"))

    def test_rejects_naive_datetime(self):
        with self.assertRaises(ValueError):
            due_reminder_date(datetime(2026, 12, 3, 20, 0), "20:00", "Asia/Ho_Chi_Minh")


if __name__ == "__main__":
    unittest.main()
