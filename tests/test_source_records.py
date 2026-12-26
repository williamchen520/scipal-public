"""Phase 1 multi-source ingestion contract tests."""

import unittest
from tests.support.env_gate import env_gated
from pathlib import Path

from services.sources.pmc_jats import PMCJatsAdapter
from services.sources.records import RawDocument, SourceRecord

SAMPLE = Path("documents_xml/PMC10360191.xml")


class SourceRecordTests(unittest.TestCase):
    def test_raw_hash_is_stable(self) -> None:
        raw = RawDocument(source="pmc", source_id="PMC1", content_type="application/xml", payload=b"x")
        self.assertEqual(raw.raw_hash, raw.raw_hash)
        self.assertTrue(raw.source_key.startswith("src_"))

    def test_invalid_level(self) -> None:
        with self.assertRaises(ValueError):
            SourceRecord(
                source="pmc", source_id="PMC1", source_schema="jats",
                title="x", raw_hash="h", full_text_level="snippet",
            )

    @env_gated(SAMPLE.exists(), "sample JATS missing")
    def test_pmc_adapter(self) -> None:
        raw, record = PMCJatsAdapter().load_file(SAMPLE)
        self.assertEqual(raw.source, "pmc")
        self.assertTrue(record.title)
        self.assertIn(record.full_text_level, {"abstract", "full_text"})
        self.assertTrue(record.paragraphs)
        self.assertEqual(record.raw_hash, raw.raw_hash)
        self.assertIn(
            record.article_type,
            {"research", "review", "systematic_review", "abstract", "other"},
        )


if __name__ == "__main__":
    unittest.main()
