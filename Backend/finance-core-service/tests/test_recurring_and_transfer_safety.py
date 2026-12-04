import datetime
import aiomysql
import unittest
from unittest.mock import AsyncMock, patch

from app.core.errors import AppError
from app.finance.repository import FinanceRepository
from app.finance.service import FinanceService


class FakeCursor:
    def __init__(self, rule):
        self.rule = rule
        self.statements = []
        self.rowcount = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def execute(self, query, params=()):
        self.statements.append((query, params))
        if query.lstrip().startswith("UPDATE recurring_rules"):
            self.rowcount = 1

    async def fetchone(self):
        return self.rule


class FakeConnection:
    def __init__(self, rule):
        self.cursor_instance = FakeCursor(rule)
        self.begin = AsyncMock()
        self.commit = AsyncMock()
        self.rollback = AsyncMock()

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


class TransferCursor(FakeCursor):
    def __init__(self):
        super().__init__(None)
        self.wallets = iter(
            [
                {"wallet_id": "wallet-a", "name": "A"},
                {"wallet_id": "wallet-b", "name": "B"},
            ]
        )

    async def execute(self, query, params=()):
        self.statements.append((query, params))
        if query.lstrip().startswith("INSERT INTO transaction_idempotency"):
            raise aiomysql.IntegrityError(1062, "duplicate")

    async def fetchone(self):
        return next(self.wallets)


class RecurringAndTransferSafetyTests(unittest.IsolatedAsyncioTestCase):
    def test_idempotency_hash_is_stable_and_payload_sensitive(self):
        first = FinanceRepository.idempotency_request_hash(
            {"amount": 10, "wallet_id": "wallet-1"}
        )
        reordered = FinanceRepository.idempotency_request_hash(
            {"wallet_id": "wallet-1", "amount": 10}
        )
        changed = FinanceRepository.idempotency_request_hash(
            {"amount": 11, "wallet_id": "wallet-1"}
        )

        self.assertEqual(first, reordered)
        self.assertNotEqual(first, changed)

    def test_next_recurring_date_handles_month_end_and_leap_year(self):
        self.assertEqual(
            FinanceRepository.get_next_recurring_date(
                datetime.date(2024, 1, 31), "MONTHLY"
            ),
            datetime.date(2024, 2, 29),
        )
        self.assertEqual(
            FinanceRepository.get_next_recurring_date(
                datetime.date(2024, 2, 29), "MONTHLY"
            ),
            datetime.date(2024, 3, 29),
        )

    def test_next_recurring_date_rejects_unknown_frequency(self):
        with self.assertRaises(ValueError):
            FinanceRepository.get_next_recurring_date(
                datetime.date(2024, 1, 1), "UNSUPPORTED"
            )

    def test_transfer_lock_order_is_independent_of_transfer_direction(self):
        forward = FinanceRepository.get_ordered_wallet_ids("wallet-b", "wallet-a")
        reverse = FinanceRepository.get_ordered_wallet_ids("wallet-a", "wallet-b")

        self.assertEqual(forward, reverse)

    async def test_stale_due_rule_is_not_counted_as_executed(self):
        expected_date = datetime.date(2024, 1, 1)
        rule = {"recurring_id": "rule-1", "next_run_date": expected_date}

        with (
            patch.object(
                FinanceRepository,
                "list_due_recurring_rules",
                new=AsyncMock(return_value=[rule]),
            ),
            patch.object(
                FinanceRepository,
                "execute_recurring_occurrence_atomic",
                new=AsyncMock(return_value=None),
            ) as execute_occurrence,
        ):
            result = await FinanceService.execute_due_recurring(user_id="user-1")

        self.assertEqual(result["executed_count"], 0)
        execute_occurrence.assert_awaited_once_with(
            recurring_id="rule-1",
            expected_next_run_date=expected_date,
            user_id="user-1",
        )

    async def test_occurrence_is_locked_and_transaction_commits_with_schedule(self):
        scheduled_date = datetime.date(2024, 1, 1)
        rule = {
            "recurring_id": "rule-1",
            "user_id": "user-1",
            "category_id": "category-1",
            "amount": 10,
            "type": "INCOME",
            "note": "",
            "frequency": "DAILY",
            "next_run_date": scheduled_date,
        }
        connection = FakeConnection(rule)
        fake_pool = FakePool(connection)

        with (
            patch("app.finance.repository.db_pool", fake_pool),
            patch.object(
                FinanceRepository,
                "_create_transaction_in_connection",
                new=AsyncMock(return_value=("transaction-1", [])),
            ) as create_transaction,
        ):
            result = await FinanceRepository.execute_recurring_occurrence_atomic(
                recurring_id="rule-1",
                expected_next_run_date=scheduled_date,
                user_id="user-1",
            )

        select_sql = connection.cursor_instance.statements[0][0]
        update_sql = connection.cursor_instance.statements[1][0]
        self.assertIn("FOR UPDATE", select_sql)
        self.assertIn("next_run_date = %s", select_sql)
        self.assertIn("UPDATE recurring_rules", update_sql)
        create_transaction.assert_awaited_once_with(
            connection,
            "user-1",
            unittest.mock.ANY,
        )
        connection.commit.assert_awaited_once()
        connection.rollback.assert_not_awaited()
        self.assertEqual(result, [])

    async def test_duplicate_idempotency_key_returns_original_transaction(self):
        existing = {"transaction_id": "existing-transaction"}
        connection = FakeConnection({})
        with (
            patch("app.finance.repository.db_pool", FakePool(connection)),
            patch.object(
                FinanceRepository,
                "_create_transaction_in_connection",
                new=AsyncMock(side_effect=aiomysql.IntegrityError(1062, "duplicate")),
            ),
            patch.object(
                FinanceRepository,
                "_get_idempotent_transaction",
                new=AsyncMock(return_value=existing),
            ) as get_existing,
        ):
            result = await FinanceRepository.create_transaction_atomic(
                "user-1",
                {"amount": 10, "type": "EXPENSE"},
                "stable-request-key-1234",
            )

        self.assertEqual(result, (existing, []))
        connection.rollback.assert_awaited_once()
        connection.commit.assert_not_awaited()
        get_existing.assert_awaited_once()

    async def test_reused_idempotency_key_with_different_payload_is_conflict(self):
        connection = FakeConnection({})
        conflict = AppError(
            "IDEMPOTENCY_KEY_REUSED",
            "Idempotency-Key đã được dùng với nội dung yêu cầu khác",
            status_code=409,
        )
        with (
            patch("app.finance.repository.db_pool", FakePool(connection)),
            patch.object(
                FinanceRepository,
                "_create_transaction_in_connection",
                new=AsyncMock(side_effect=aiomysql.IntegrityError(1062, "duplicate")),
            ),
            patch.object(
                FinanceRepository,
                "_get_idempotent_transaction",
                new=AsyncMock(side_effect=conflict),
            ),
        ):
            with self.assertRaises(AppError) as raised:
                await FinanceRepository.create_transaction_atomic(
                    "user-1",
                    {"amount": 20, "type": "EXPENSE"},
                    "stable-request-key-1234",
                )

        self.assertEqual(raised.exception.status_code, 409)
        connection.rollback.assert_awaited_once()

    async def test_duplicate_transfer_key_rolls_back_balance_updates_and_returns_original(self):
        existing = {"transaction_id": "existing-transfer"}
        connection = FakeConnection({})
        connection.cursor_instance = TransferCursor()
        with (
            patch("app.finance.repository.db_pool", FakePool(connection)),
            patch.object(
                FinanceRepository,
                "_get_idempotent_transaction",
                new=AsyncMock(return_value=existing),
            ),
        ):
            result = await FinanceRepository.create_transfer_atomic(
                "user-1",
                "wallet-a",
                "wallet-b",
                25,
                "Transfer",
                datetime.datetime(2024, 1, 1),
                "stable-transfer-key-1234",
            )

        self.assertEqual(result, existing)
        connection.rollback.assert_awaited_once()
        connection.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
