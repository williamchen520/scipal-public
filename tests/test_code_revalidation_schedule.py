"""Scheduled code revalidation bridge tests."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from scripts import schedule_code_revalidation as schedule


def _row(commit: str = "abc123") -> dict:
    return {
        "library_id": "lib_1",
        "snapshot_id": "snap_1",
        "commit_sha": commit,
        "repo_url": "D:/repo",
    }


class CodeRevalidationScheduleTest(unittest.TestCase):
    def test_local_head_returns_git_head(self):
        with mock.patch.object(schedule, "subprocess") as proc, \
             mock.patch.object(schedule.Path, "exists", return_value=True):
            proc.run.return_value = SimpleNamespace(returncode=0, stdout="abc123\n")
            self.assertEqual(schedule.local_head("D:/repo"), "abc123")

    def test_remote_source_is_skipped(self):
        plan = schedule.plan_row(
            _row(), head_fn=lambda _url: "",
        )
        self.assertEqual(plan["status"], "skipped")

    def test_plan_fresh_and_stale(self):
        self.assertEqual(
            schedule.plan_row(_row(), head_fn=lambda _url: "abc123")["status"],
            "fresh",
        )
        self.assertEqual(
            schedule.plan_row(_row(), head_fn=lambda _url: "different")["status"],
            "stale",
        )

    def test_run_once_marks_revalidation(self):
        conn = mock.Mock()
        with mock.patch.object(schedule, "active_snapshots", return_value=[_row()]), \
             mock.patch.object(schedule, "mark_revalidation") as mark:
            results = schedule.run_once(
                conn, library_ids=[], actor="cron", dry_run=False,
                head_fn=lambda _url: "abc123",
            )
        self.assertEqual(results[0]["status"], "fresh")
        mark.assert_called_once()
        self.assertEqual(mark.call_args.kwargs["status"], "fresh")

    def test_dry_run_does_not_write(self):
        conn = mock.Mock()
        with mock.patch.object(schedule, "active_snapshots", return_value=[_row()]), \
             mock.patch.object(schedule, "mark_revalidation") as mark:
            results = schedule.run_once(
                conn, library_ids=[], actor="cron", dry_run=True,
                head_fn=lambda _url: "abc123",
            )
        self.assertTrue(results[0]["dry_run"])
        mark.assert_not_called()


if __name__ == "__main__":
    unittest.main()
