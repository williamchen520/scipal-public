"""Idempotency cleanup counter tests."""

from __future__ import annotations

import unittest
from unittest import mock

from scripts.cleanup_idempotency import cleanup


class _Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value


class _Conn:
    def __init__(self):
        self.deletes = 0

    def execute(self, sql, params=None):
        if sql.lstrip().startswith("DELETE"):
            self.deletes += 1
            return _Result(None)
        return _Result({"n": 3 if "completed" in sql else 2})


class CleanupTests(unittest.TestCase):
    def test_dry_run_does_not_delete(self) -> None:
        conn = _Conn()
        with mock.patch("scripts.cleanup_idempotency.core_connection") as factory:
            factory.return_value.__enter__.return_value = conn
            result = cleanup(dry_run=True)
        self.assertEqual(result, {"completed": 3, "in_progress": 2, "dry_run": 1})
        self.assertEqual(conn.deletes, 0)

    def test_delete_runs_both_statements(self) -> None:
        conn = _Conn()
        with mock.patch("scripts.cleanup_idempotency.core_connection") as factory:
            factory.return_value.__enter__.return_value = conn
            cleanup()
        self.assertEqual(conn.deletes, 2)


if __name__ == "__main__":
    unittest.main()
