import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import database
from app.main import _get_current_bill_period, get_bills, get_bills_history, mark_bill_paid


class AllowanceBillingTest(unittest.IsolatedAsyncioTestCase):
    async def test_regeneration_keeps_paid_amounts_and_caps_unpaid_amounts(self):
        with TemporaryDirectory() as temp_dir, patch.object(
            database, "DB_PATH", str(Path(temp_dir) / "test.db")
        ):
            database.init_db()
            start, end = _get_current_bill_period()
            with database.get_db() as conn:
                for name in ("Paid", "Unpaid"):
                    conn.execute(
                        """INSERT INTO tests
                           (student_name, age, grade_level, num_questions,
                            score, total_questions, completed, completed_at)
                           VALUES (?, 10, 5, 5, 10, 5, 1, ?)""",
                        (name, start),
                    )
                    conn.execute(
                        """INSERT INTO allowance_bills
                           (student_name, period_start, period_end,
                            earned_amount, adjustment, total_due)
                           VALUES (?, ?, ?, 2.0, 0.5, 2.5)""",
                        (name, start, end),
                    )
                paid_id = conn.execute(
                    "SELECT id FROM allowance_bills WHERE student_name = 'Paid'"
                ).fetchone()["id"]

            await mark_bill_paid(paid_id, _admin="admin")
            weekly = await get_bills(period_start=start, period_end=end, _admin="admin")
            history = await get_bills_history(_admin="admin")

            for summary in (weekly, history):
                self.assertEqual(summary.total_paid, 2.5)
                self.assertEqual(summary.total_unpaid, 1.5)
                paid, unpaid = summary.bills
                self.assertEqual((paid.earned_amount, paid.total_due), (2.0, 2.5))
                self.assertEqual(paid.transactions[0].amount, 2.5)
                self.assertEqual((unpaid.earned_amount, unpaid.total_due), (1.0, 1.5))

    async def test_bills_queries_are_batched_and_skip_noop_writes(self):
        with TemporaryDirectory() as temp_dir, patch.object(
            database, "DB_PATH", str(Path(temp_dir) / "test.db")
        ):
            database.init_db()
            start, end = _get_current_bill_period()
            with database.get_db() as conn:
                for i in range(15):
                    name = f"Student_{i:02d}"
                    conn.execute(
                        """INSERT INTO tests
                           (student_name, age, grade_level, num_questions,
                            score, total_questions, completed, completed_at)
                           VALUES (?, 10, 5, 5, 5, 5, 1, ?)""",
                        (name, start),
                    )
                    cur = conn.execute(
                        """INSERT INTO allowance_bills
                           (student_name, period_start, period_end,
                            earned_amount, adjustment, total_due)
                           VALUES (?, ?, ?, 1.0, 0.0, 1.0)""",
                        (name, start, end),
                    )
                    bid = cur.lastrowid
                    conn.execute(
                        """INSERT INTO allowance_transactions
                           (student_name, bill_id, transaction_type, amount, note, created_at)
                           VALUES (?, ?, 'add', 0.25, 'First', '2026-01-01T10:00:00')""",
                        (name, bid),
                    )
                    conn.execute(
                        """INSERT INTO allowance_transactions
                           (student_name, bill_id, transaction_type, amount, note, created_at)
                           VALUES (?, ?, 'add', 0.50, 'Second', '2026-01-02T10:00:00')""",
                        (name, bid),
                    )

            orig_get_conn = database.get_connection

            async def run_and_trace(coro):
                queries: list[str] = []

                def traced():
                    conn = orig_get_conn()
                    conn.set_trace_callback(queries.append)
                    return conn

                with patch.object(database, "get_connection", side_effect=traced):
                    result = await coro
                return result, queries

            weekly, weekly_sql = await run_and_trace(
                get_bills(period_start=start, period_end=end, _admin="admin")
            )
            history, history_sql = await run_and_trace(
                get_bills_history(_admin="admin")
            )

            self.assertEqual(len(weekly.bills), 15)
            self.assertEqual(len(history.bills), 15)
            for summary in (weekly, history):
                for bill in summary.bills:
                    self.assertEqual([t.note for t in bill.transactions], ["Second", "First"])

            # Constant query count (no N+1) and no writes when totals are unchanged
            self.assertLessEqual(len(weekly_sql), 10)
            self.assertLessEqual(len(history_sql), 10)
            for sql_list in (weekly_sql, history_sql):
                writes = [
                    q for q in sql_list
                    if q.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
                ]
                self.assertEqual(writes, [])
