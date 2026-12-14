"""API-22c: protocol workspace ownership, read path."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ProtocolWorkspaceScopeTests(unittest.TestCase):
    def test_migration_adds_ownership_to_three_tables(self) -> None:
        sql = (ROOT / "deploy/sql/096_protocol_workspace.sql").read_text(encoding="utf-8")
        for table in ("protocol_imports", "protocol_runs", "protocol_run_files"):
            self.assertIn(table, sql)
        self.assertIn("workspace_id", sql)
        self.assertIn("created_by", sql)

    def test_read_path_filters_workspace(self) -> None:
        route = (ROOT / "routes/protocols.py").read_text(encoding="utf-8")
        read = (ROOT / "services/protocols/pg_read.py").read_text(encoding="utf-8")
        self.assertIn("X-SCIPAL-Workspace-Id", route)
        self.assertIn("workspace_id", read)


if __name__ == "__main__":
    unittest.main()
