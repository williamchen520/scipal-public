"""Negative tests for architecture guard rule kinds.

Each test creates one deliberate violation and asserts the executor reports it.
route-unique-owner is checked by arch-guard CI because it imports the Flask app.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from flask import Flask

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

    def test_route_unique_reports_duplicate_owner(self) -> None:
        app = Flask(__name__)
        app.add_url_rule("/dup", "alpha.dup", lambda: "a")
        app.add_url_rule("/dup", "beta.dup", lambda: "b")
        fake = ModuleType("api_server")
        fake.app = app
        with patch.dict(sys.modules, {"api_server": fake}):
            violations = guard.check_route_unique({}, self.args)
        self.assertEqual(len(violations), 1)
        self.assertIn("alpha", violations[0]["detail"])
        self.assertIn("beta", violations[0]["detail"])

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

    def test_forbid_pattern_reports_new_forbidden_import(self) -> None:
        path = self.root / "services" / "x.py"
        path.write_text("import forbidden_pkg\nforbidden_pkg.connect('x')\n", encoding="utf-8")
        rule = {"params": {"scope": "services/**/*.py", "pattern": r"forbidden_pkg\.connect\("}}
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
