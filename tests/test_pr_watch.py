"""PR watch state tests."""

from __future__ import annotations

import unittest

from scripts.merge_when_green import summarize_checks
from scripts.pr_watch import signature


class PrWatchTests(unittest.TestCase):
    def test_signature_changes_when_pending_becomes_green(self) -> None:
        pending = summarize_checks([{"name": "tests", "status": "in_progress", "conclusion": None, "started_at": "x", "id": 1}])
        green = summarize_checks([{"name": "tests", "status": "completed", "conclusion": "success", "started_at": "x", "id": 2}])
        self.assertNotEqual(signature("abc", pending), signature("abc", green))

    def test_signature_changes_on_red(self) -> None:
        green = summarize_checks([{"name": "tests", "status": "completed", "conclusion": "success", "started_at": "x", "id": 1}])
        red = summarize_checks([{"name": "tests", "status": "completed", "conclusion": "failure", "started_at": "x", "id": 2}])
        self.assertNotEqual(signature("abc", green), signature("abc", red))


if __name__ == "__main__":
    unittest.main()
