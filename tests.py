import os
import tempfile
import unittest
from datetime import date

import database
from utils.leave_utils import calculate_leave_days


class LeaveCalculationTests(unittest.TestCase):
    def test_monday_to_saturday_includes_saturday(self):
        self.assertEqual(
            calculate_leave_days(date(2026, 11, 30), date(2026, 12, 5)),
            6,
        )

    def test_monday_to_sunday_excludes_sunday(self):
        self.assertEqual(
            calculate_leave_days(date(2026, 11, 30), date(2026, 12, 6)),
            6,
        )

    def test_sunday_alone_is_zero(self):
        self.assertEqual(
            calculate_leave_days(date(2026, 12, 6), date(2026, 12, 6)),
            0,
        )

    def test_reversed_dates_are_zero(self):
        self.assertEqual(
            calculate_leave_days(date(2026, 12, 10), date(2026, 12, 9)),
            0,
        )


class OverlapTests(unittest.TestCase):
    def setUp(self):
        handle, path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        os.unlink(path)
        self.original_database = database.DATABASE
        database.DATABASE = path
        database.init_db()
        self.db_path = path

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
        database.DATABASE = self.original_database

    def test_overlap_detected_for_pending_request(self):
        connection = database.get_db_connection()
        connection.execute(
            """
            INSERT INTO leave_requests
            (employee_id, start_date, end_date, total_days, reason, status, applied_at)
            VALUES (2, '2026-12-10', '2026-12-15', 5, 'Test', 'Pending', '2026-12-01')
            """
        )
        connection.commit()
        connection.close()
        self.assertTrue(
            database.check_leave_overlap(2, "2026-12-14", "2026-12-16")
        )

    def test_rejected_request_does_not_overlap(self):
        connection = database.get_db_connection()
        connection.execute(
            """
            INSERT INTO leave_requests
            (employee_id, start_date, end_date, total_days, reason, status, applied_at)
            VALUES (2, '2026-12-10', '2026-12-15', 5, 'Test', 'Rejected', '2026-12-01')
            """
        )
        connection.commit()
        connection.close()
        self.assertFalse(
            database.check_leave_overlap(2, "2026-12-11", "2026-12-12")
        )


if __name__ == "__main__":
    unittest.main()
