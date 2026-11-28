"""P3.7 green notifier contract."""

from __future__ import annotations

import unittest

from scripts.merge_when_green import summarize_checks
from scripts.pr_green_notifier import comment_body, marker


def run(name, status, conclusion, started="2026-01-01T00:00:00Z", ident=1):
    return {"name": name, "status": status, "conclusion": conclusion, "started_at": started, "id": ident}


class GreenNotifierTests(unittest.TestCase):
    def test_green_marker_and_no_approval(self) -> None:
        summary = summarize_checks([run("tests", "completed", "success")])
        body = comment_body("abc123", summary, [])
        self.assertIn(marker("abc123", "green"), body)
        self.assertIn("批准执行", body)
        self.assertIn("不自动 merge", body)
        self.assertNotIn("governance-approved", body)
        self.assertNotIn("merge-approved", body)

    def test_red_lists_failure(self) -> None:
        summary = summarize_checks([run("tests", "completed", "failure")])
        body = comment_body("abc123", summary, [])
        self.assertIn(marker("abc123", "red"), body)
        self.assertIn("`tests`", body)

    def test_pending_is_not_red(self) -> None:
        summary = summarize_checks([run("tests", "in_progress", None)])
        body = comment_body("abc123", summary, [])
        self.assertIn("⏳", body)


if __name__ == "__main__":
    unittest.main()
