"""Negative tests for architecture guard rule kinds.

Each test creates one deliberate violation and asserts the executor reports it.
route-unique-owner is checked by arch-guard CI because it imports the Flask app.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import guard


class ArchGuardNegativeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "services").mkdir()
        self.args = SimpleNamespace(staged=False, base_ref="")

    def _run(self, fn, rule):
        with patch.object(guard, "ROOT", self.root):
            return fn(rule, self.args)

    def test_deadline_scan_reports_expired_todo(self) -> None:
        path = self.root / "services" / "x.py"
        path.write_text("TODO(decouple, deadline=" + "2020-01-01)\n", encoding="utf-8")
        rule = {
            "params": {
                "scope": "services/**/*.py",
                "pattern": r"TODO\(decouple, deadline=(\d{4}-\d{2}-\d{2})\)",
            }
        }
        self.assertEqual(len(self._run(guard.check_deadline, rule)), 1)

    def test_forbid_pattern_reports_new_sqlite(self) -> None:
        path = self.root / "services" / "x.py"
        path.write_text("import sqlite3\nsqlite3.connect('x')\n", encoding="utf-8")
        rule = {"params": {"scope": "services/**/*.py", "pattern": r"sqlite3\.connect\("}}
        self.assertEqual(len(self._run(guard.check_forbid_pattern, rule)), 1)

    def test_forbid_import_reports_module(self) -> None:
        path = self.root / "services" / "x.py"
        path.write_text("import forbidden_pkg\n", encoding="utf-8")
        rule = {"params": {"scope": "services/**/*.py", "modules": ["forbidden_pkg"]}}
        self.assertEqual(len(self._run(guard.check_forbid_import, rule)), 1)

    def test_forbid_import_reports_symbol(self) -> None:
        path = self.root / "services" / "x.py"
        path.write_text("from package import forbidden_symbol\n", encoding="utf-8")
        rule = {"params": {"scope": "services/**/*.py", "names": ["forbidden_symbol"]}}
        self.assertEqual(len(self._run(guard.check_forbid_import, rule)), 1)


if __name__ == "__main__":
    unittest.main()
