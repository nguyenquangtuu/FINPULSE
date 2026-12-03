import datetime
import unittest

from app.finance.repository import FinanceRepository


class BudgetPeriodTests(unittest.TestCase):
    def test_month_uses_full_calendar_month(self):
        start, end = FinanceRepository.get_budget_period_dates(
            "MONTH", datetime.date(2026, 12, 3)
        )

        self.assertEqual(start, datetime.date(2026, 12, 1))
        self.assertEqual(end, datetime.date(2026, 12, 31))

    def test_month_handles_leap_february(self):
        start, end = FinanceRepository.get_budget_period_dates(
            "MONTH", datetime.date(2024, 2, 29)
        )

        self.assertEqual(start, datetime.date(2024, 2, 1))
        self.assertEqual(end, datetime.date(2024, 2, 29))

    def test_calendar_month_range_handles_december_and_leap_year(self):
        december = FinanceRepository.get_calendar_month_dates(2026, 12)
        february = FinanceRepository.get_calendar_month_dates(2024, 2)

        self.assertEqual(
            december,
            (datetime.date(2026, 12, 1), datetime.date(2026, 12, 31)),
        )
        self.assertEqual(
            february,
            (datetime.date(2024, 2, 1), datetime.date(2024, 2, 29)),
        )

    def test_calendar_month_range_rejects_invalid_month(self):
        with self.assertRaises(ValueError):
            FinanceRepository.get_calendar_month_dates(2026, 13)

    def test_week_starts_on_monday_and_can_cross_month_boundary(self):
        start, end = FinanceRepository.get_budget_period_dates(
            "WEEK", datetime.date(2026, 12, 3)
        )

        self.assertEqual(start, datetime.date(2026, 11, 30))
        self.assertEqual(end, datetime.date(2026, 12, 6))

    def test_year_uses_calendar_year(self):
        start, end = FinanceRepository.get_budget_period_dates(
            "YEAR", datetime.date(2026, 12, 3)
        )

        self.assertEqual(start, datetime.date(2026, 1, 1))
        self.assertEqual(end, datetime.date(2026, 12, 31))

    def test_timezone_aware_datetime_uses_vietnam_calendar_date(self):
        start, end = FinanceRepository.get_budget_period_dates(
            "MONTH",
            datetime.datetime(
                2026, 12, 31, 18, 0, tzinfo=datetime.timezone.utc
            ),
        )

        self.assertEqual(start, datetime.date(2027, 1, 1))
        self.assertEqual(end, datetime.date(2027, 1, 31))

    def test_unknown_period_is_rejected(self):
        with self.assertRaises(ValueError):
            FinanceRepository.get_budget_period_dates(
                "DAY", datetime.date(2026, 12, 3)
            )


if __name__ == "__main__":
    unittest.main()
