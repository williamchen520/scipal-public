"""NS-04: branch guard rejects commits on protected branches."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from scripts import branch_guard

ROOT = Path(__file__).resolve().parent.parent


class BranchGuardTests(unittest.TestCase):
    def test_protected_branches_are_blocked(self) -> None:
        for branch in ("dev", "master", "main"):
            allowed, message = branch_guard.evaluate(branch)
            self.assertFalse(allowed, branch)
            self.assertIn("BRANCH_GUARD_BLOCKED", message)

    def test_task_branch_and_detached_head_are_allowed(self) -> None:
        for branch in ("task/parser-fix", "fix/ns05-shared-rate-limit", ""):
            allowed, message = branch_guard.evaluate(branch)
            self.assertTrue(allowed, branch)
            self.assertIn("BRANCH_GUARD_OK", message)

    def test_override_allows_protected_branch(self) -> None:
        allowed, message = branch_guard.evaluate("dev", override=True)
        self.assertTrue(allowed)
        self.assertIn("BRANCH_GUARD_OVERRIDDEN", message)

    def test_cli_uses_current_branch(self) -> None:
        with mock.patch.object(branch_guard, "current_branch", return_value="dev"):
            from io import StringIO
            from contextlib import redirect_stderr

            stderr = StringIO()
            with redirect_stderr(stderr):
                self.assertEqual(branch_guard.main([]), 1)
            self.assertIn("BRANCH_GUARD_BLOCKED", stderr.getvalue())
        with mock.patch.object(branch_guard, "current_branch", return_value="task/x"):
            self.assertEqual(branch_guard.main([]), 0)

    def test_pre_commit_hook_runs_guard_first(self) -> None:
        text = (ROOT / ".githooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("python scripts/branch_guard.py", text)
        self.assertLess(
            text.index("scripts/branch_guard.py"),
            text.index("scripts/precheck_stock_module.py"),
        )


if __name__ == "__main__":
    unittest.main()
