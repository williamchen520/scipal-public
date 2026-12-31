"""Trusted CI requires platform-identity approval for protected paths."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from scripts import check_human_review as gate

ROOT = Path(__file__).resolve().parents[1]
HEAD = "c" * 40


class HumanReviewGateTests(unittest.TestCase):
    def test_protected_paths_cover_architecture_ci_and_scripts(self) -> None:
        paths = [
            "ARCHITECTURE.json",
            "scripts/check_human_review.py",
            ".github/workflows/governance-gate.yml",
            "deploy/migrations.lock.json",
            "README.md",
        ]
        self.assertEqual(
            gate.protected_changes(paths),
            [
                ".github/workflows/governance-gate.yml",
                "ARCHITECTURE.json",
                "deploy/migrations.lock.json",
                "scripts/check_human_review.py",
            ],
        )

    def test_approval_requires_current_head_and_trusted_human(self) -> None:
        reviews = [
            {
                "state": "APPROVED",
                "commit_id": HEAD,
                "author_association": "MEMBER",
                "user": {"login": "reviewer", "type": "User"},
            }
        ]
        self.assertEqual(
            gate.approved_by_human(reviews, head=HEAD, author="author"),
            ["reviewer"],
        )
        stale = [{**reviews[0], "commit_id": "d" * 40}]
        self.assertEqual(gate.approved_by_human(stale, head=HEAD, author="author"), [])
        self.assertEqual(
            gate.approved_by_human(reviews, head=HEAD, author="reviewer"), []
        )
        bot = [{**reviews[0], "user": {"login": "bot", "type": "Bot"}}]
        self.assertEqual(gate.approved_by_human(bot, head=HEAD, author="author"), [])
        outsider = [{**reviews[0], "author_association": "CONTRIBUTOR"}]
        self.assertEqual(
            gate.approved_by_human(outsider, head=HEAD, author="author"), []
        )

    def test_latest_review_of_each_reviewer_wins(self) -> None:
        reviews = [
            {
                "state": "APPROVED",
                "commit_id": HEAD,
                "submitted_at": "2026-12-31T00:00:00Z",
                "author_association": "COLLABORATOR",
                "user": {"login": "reviewer", "type": "User"},
            },
            {
                "state": "CHANGES_REQUESTED",
                "commit_id": HEAD,
                "submitted_at": "2026-12-31T01:00:00Z",
                "author_association": "COLLABORATOR",
                "user": {"login": "reviewer", "type": "User"},
            },
        ]
        self.assertEqual(gate.approved_by_human(reviews, head=HEAD, author="author"), [])

    def test_no_protected_changes_does_not_need_a_token(self) -> None:
        with mock.patch.object(gate, "changed_paths", return_value=["README.md"]):
            self.assertEqual(
                gate.main([
                    "--repo", "owner/repo", "--pr", "1",
                    "--base", "a" * 40, "--head", HEAD,
                    "--author", "author",
                ]),
                0,
            )
        with mock.patch.object(
            gate, "changed_paths", return_value=["ARCHITECTURE.json"]
        ), mock.patch.dict(gate.os.environ, {"GITHUB_TOKEN": ""}, clear=False):
            self.assertEqual(
                gate.main([
                    "--repo", "owner/repo", "--pr", "1",
                    "--base", "a" * 40, "--head", HEAD,
                    "--author", "author",
                ]),
                2,
            )

    def test_governance_workflow_runs_gate_from_base_checkout(self) -> None:
        text = (ROOT / ".github" / "workflows" / "governance-gate.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", text)
        self.assertIn("pull-requests: read", text)
        self.assertIn("scripts/check_human_review.py", text)


if __name__ == "__main__":
    unittest.main()
