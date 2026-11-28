"""S9 Phase 2 worker helpers."""

from __future__ import annotations

import unittest

from services.scheduler.worker import backoff_seconds, validate_paper_input


class WorkerHelpersTests(unittest.TestCase):
    def test_backoff(self) -> None:
        self.assertEqual(backoff_seconds(1), 5)
        self.assertEqual(backoff_seconds(2), 30)
        self.assertEqual(backoff_seconds(3), 120)

    def test_paper_input(self) -> None:
        self.assertEqual(validate_paper_input({"paper_id": "p1"}), "p1")
        with self.assertRaises(ValueError):
            validate_paper_input({})


if __name__ == "__main__":
    unittest.main()
