"""W1.3 runtime SQLite inventory tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.sqlite_runtime_audit import guard_installed, scan_tree


class SqliteRuntimeAuditTest(unittest.TestCase):
    def test_runtime_import_flagged(self):
        root = Path(tempfile.mkdtemp())
        path = root / "services" / "review" / "x.py"
        path.parent.mkdir(parents=True)
        path.write_text("import sqlite3\nsqlite3.connect('x.db')\n", encoding="utf-8")
        hits = scan_tree(root)
        self.assertEqual(len(hits), 2)
        self.assertTrue(all(hit.kind == "runtime_import" for hit in hits))

    def test_guard_wiring_detected(self):
        root = Path(tempfile.mkdtemp())
        (root / "api_server_factory.py").write_text(
            "def create_app():\n    install_sqlite_guard()\n", encoding="utf-8"
        )
        self.assertTrue(guard_installed(root))


if __name__ == "__main__":
    unittest.main()
