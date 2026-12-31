"""Citation projection table must be present in the migration chain."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CrossPaperIndexMigrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.migration = ROOT / "deploy/sql/155_cross_paper_index.sql"
        self.text = self.migration.read_text(encoding="utf-8")
        self.lock = json.loads(
            (ROOT / "deploy/migrations.lock.json").read_text(encoding="utf-8")
        )

    def test_migration_is_registered_in_lock(self) -> None:
        entries = {
            item["version"]: item for item in self.lock["migrations"]
        }
        self.assertIn("155_cross_paper_index", entries)
        self.assertEqual(
            entries["155_cross_paper_index"]["file"],
            "deploy/sql/155_cross_paper_index.sql",
        )

    def test_projection_table_and_grants_are_declared(self) -> None:
        self.assertIn("CREATE TABLE IF NOT EXISTS public.cross_paper_index", self.text)
        self.assertIn("link_id text PRIMARY KEY", self.text)
        self.assertIn("ON public.cross_paper_index (source_paper_id, relation)", self.text)
        self.assertIn("ON public.cross_paper_index (target_paper_id, relation)", self.text)
        self.assertIn(
            "ON public.cross_paper_index TO scipal_corpus_writer;", self.text
        )
        self.assertIn(
            "GRANT SELECT ON public.cross_paper_index TO scipal_corpus_reader;",
            self.text,
        )


if __name__ == "__main__":
    unittest.main()
