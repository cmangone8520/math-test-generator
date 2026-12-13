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
