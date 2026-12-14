"""H5: schema source-of-truth and archive markers."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SchemaSourcesTest(unittest.TestCase):
    def test_decision_doc_names_canonical_sources(self) -> None:
        text = (ROOT / "docs/architecture/schema-sources.md").read_text(encoding="utf-8")
        self.assertIn("deploy/sql/scipal_core_schema.sql", text)
        self.assertIn("code_rag/schema.sql", text)
        self.assertIn("bio_viz/schema.sql", text)

    def test_archived_files_are_marked(self) -> None:
        for path in (
            ROOT / "build_db/postgres_schema_v2.sql",
            ROOT / "database/init_db.py",
            ROOT / "build_db/claim_pilot_schema.py",
        ):
            head = path.read_text(encoding="utf-8")[:300]
            self.assertIn("ARCHIVED", head, path)

    def test_canonical_schema_still_declares_papers(self) -> None:
        text = (ROOT / "deploy/sql/scipal_corpus_schema.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE public.papers", text)


if __name__ == "__main__":
    unittest.main()
