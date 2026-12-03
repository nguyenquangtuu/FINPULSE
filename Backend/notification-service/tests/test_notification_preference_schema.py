import unittest

from app.notifications.schemas import NotificationPreferenceUpdate


class NotificationPreferenceSchemaTests(unittest.TestCase):
    def test_accepts_valid_time_and_timezone(self):
        payload = NotificationPreferenceUpdate(
            daily_reminder_time="08:05",
            timezone="Asia/Ho_Chi_Minh",
        )
        self.assertEqual(payload.daily_reminder_time, "08:05")
        self.assertEqual(payload.timezone, "Asia/Ho_Chi_Minh")

    def test_rejects_invalid_time_and_timezone(self):
        for field, value in (
            ("daily_reminder_time", "25:90"),
            ("daily_reminder_time", "8:05"),
            ("timezone", "Unknown/Timezone"),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    NotificationPreferenceUpdate(**{field: value})


if __name__ == "__main__":
    unittest.main()
