"""API-22a: audit ledger/event workspace ownership."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class AuditWorkspaceScopeTests(unittest.TestCase):
    def test_migration_adds_workspace_and_creator(self) -> None:
        sql = (ROOT / "deploy/sql/094_audit_workspace.sql").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS workspace_id", sql)
        self.assertIn("ADD COLUMN IF NOT EXISTS created_by", sql)
        self.assertIn("audit_ledger_workspace_idx", sql)

    def test_store_and_route_filter_workspace(self) -> None:
        store = (ROOT / "services/audit/pg_store.py").read_text(encoding="utf-8")
        route = (ROOT / "routes/ledger.py").read_text(encoding="utf-8")
        self.assertIn("workspace_id = %s", store)
        self.assertIn("_ws()", route)


if __name__ == "__main__":
    unittest.main()
