from __future__ import annotations

import unittest

from scripts.merge_when_green import summarize_checks


def run(name: str, status: str, conclusion: str | None, started: str = "2026-01-01T00:00:00Z", ident: int = 1):
    return {
        "name": name,
        "status": status,
        "conclusion": conclusion,
        "started_at": started,
        "id": ident,
    }


class MergeGateTests(unittest.TestCase):
    def test_all_green(self) -> None:
        summary = summarize_checks([run("tests", "completed", "success"), run("gate", "completed", "skipped")])
        self.assertTrue(summary.green)
        self.assertEqual(summary.red, [])

    def test_pending_blocks(self) -> None:
        summary = summarize_checks([run("tests", "in_progress", None)])
        self.assertFalse(summary.green)
        self.assertEqual(summary.pending, ["tests"])

    def test_red_blocks(self) -> None:
        summary = summarize_checks([run("tests", "completed", "failure")])
        self.assertFalse(summary.green)
        self.assertEqual(summary.red, ["tests"])

    def test_newer_success_replaces_old_failure(self) -> None:
        summary = summarize_checks(
            [
                run("check", "completed", "failure", "2026-01-01T00:00:00Z", 1),
                run("check", "completed", "success", "2026-01-01T00:01:00Z", 2),
            ]
        )
        self.assertTrue(summary.green)
        self.assertEqual(summary.latest["check"], "success")

    def test_empty_is_not_green(self) -> None:
        self.assertFalse(summarize_checks([]).green)


if __name__ == "__main__":
    unittest.main()
