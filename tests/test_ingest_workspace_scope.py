"""API-22b: ingest task workspace ownership."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class IngestWorkspaceScopeTests(unittest.TestCase):
    def test_migration_adds_ownership(self) -> None:
        sql = (ROOT / "deploy/sql/095_ingest_tasks_workspace.sql").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS requested_by", sql)
        self.assertIn("ADD COLUMN IF NOT EXISTS workspace_id", sql)
        self.assertIn("ingest_tasks_workspace_idx", sql)

    def test_route_and_store_filter_workspace(self) -> None:
        route = (ROOT / "routes/ingest.py").read_text(encoding="utf-8")
        store = (ROOT / "services/search/ingest_tasks.py").read_text(encoding="utf-8")
        self.assertIn("X-SCIPAL-Workspace-Id", route)
        self.assertIn("workspace_id", store)


if __name__ == "__main__":
    unittest.main()
