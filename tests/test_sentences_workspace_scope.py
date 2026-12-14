"""API-07: sentences workspace ownership migration and filters."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SentencesWorkspaceScopeTests(unittest.TestCase):
    def test_migration_adds_workspace_id(self) -> None:
        sql = (ROOT / "deploy/sql/093_sentences_workspace.sql").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN IF NOT EXISTS workspace_id", sql)
        self.assertIn("sentences_workspace_id_idx", sql)

    def test_evidence_queries_filter_workspace(self) -> None:
        code = (ROOT / "routes/evidence.py").read_text(encoding="utf-8")
        self.assertIn("FROM sentences", code)
        self.assertIn("workspace_id = %s", code)


if __name__ == "__main__":
    unittest.main()
