"""P2-01: ARCHITECTURE.json changes require an explicit human marker."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import check_architecture_approval as gate


class ArchitectureApprovalTests(unittest.TestCase):
    def test_commit_without_marker_is_reported(self) -> None:
        commits = [
            ("a" * 40, "docs: update arch without marker"),
            ("b" * 40, "docs: update arch [APPROVED_BY_HUMAN]"),
        ]
        with mock.patch.object(gate, "architecture_commits", return_value=commits):
            missing = gate.missing_approvals("base", "head")
        self.assertEqual(missing, ["a" * 40])

    def test_marker_in_any_commit_body_passes(self) -> None:
        with mock.patch.object(
            gate,
            "architecture_commits",
            return_value=[("b" * 40, "x\n\n[APPROVED_BY_HUMAN]\n")],
        ):
            self.assertEqual(gate.missing_approvals("base", "head"), [])

    def test_real_git_range_checks_only_architecture_commits(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "tester"], cwd=root, check=True)
            (root / "ARCHITECTURE.json").write_text("{}", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=root, check=True)
            base = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip()
            (root / "ARCHITECTURE.json").write_text('{"x": 1}', encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "docs: alter arch"], cwd=root, check=True)
            with mock.patch.object(gate, "ROOT", root):
                missing = gate.missing_approvals(base, "HEAD")
            self.assertEqual(len(missing), 1)


if __name__ == "__main__":
    unittest.main()
