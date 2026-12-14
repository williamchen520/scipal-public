"""API-08: papers workspace ownership migration and read filters."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PapersWorkspaceScopeTests(unittest.TestCase):
    def test_migration_adds_workspace_id(self) -> None:
        sql = (ROOT / "deploy/sql/092_papers_workspace.sql").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS workspace_id", sql)
        self.assertIn("papers_workspace_id_idx", sql)

    def test_read_router_filters_papers_by_workspace(self) -> None:
        code = (ROOT / "services/db/read_router.py").read_text(encoding="utf-8")
        self.assertIn("FROM papers", code)
        self.assertIn("workspace_id = %s", code)


if __name__ == "__main__":
    unittest.main()
