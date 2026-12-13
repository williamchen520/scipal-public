"""Phase 4 discovery and corpus snapshot."""

import unittest
from unittest.mock import patch

from services.sources.discovery import discover
from services.sources.gate import GateResult
from services.sources.records import RawDocument, SourceRecord
from services.sources.snapshot import build_snapshot, snapshot_id


class FakeAdapter:
    def __init__(self, source: str, record: SourceRecord) -> None:
        self.source = source
        self._record = record

    def fetch(self, query: str, limit: int = 20):
        return [RawDocument(self.source, self._record.source_id, "text/plain", b"x", "fake")]

    def parse(self, raw):
        return self._record


class Phase4Test(unittest.TestCase):
    def test_snapshot_is_stable_and_content_sensitive(self) -> None:
        first = snapshot_id([("paper_1", "a"), ("paper_2", "b")])
        second = snapshot_id([("paper_2", "b"), ("paper_1", "a")])
        self.assertEqual(first, second)
        self.assertNotEqual(first, snapshot_id([("paper_1", "changed"), ("paper_2", "b")]))

    def test_build_snapshot_uses_content_hash(self) -> None:
        class Conn:
            def execute(self, sql, params):
                return self

            def fetchall(self):
                return [("paper_1", "hash-a")]

        self.assertEqual(
            build_snapshot(["paper_1"], conn=Conn()),
            snapshot_id([("paper_1", "hash-a")]),
        )

    def test_discovery_dedupes_and_gates(self) -> None:
        pmc = SourceRecord("pmc", "PMC1", "jats", "T", doi="10.1/x", full_text_level="full_text", license="CC BY 4.0", raw_hash="a")
        crossref = SourceRecord("crossref", "10.1/x", "crossref-json", "T", doi="10.1/x", full_text_level="metadata_only", raw_hash="b")
        with patch("services.sources.discovery.ADAPTERS", {"pmc": FakeAdapter("pmc", pmc), "crossref": FakeAdapter("crossref", crossref)}):
            items = discover("q", sources=("pmc", "crossref"), limit=2)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].record.source, "pmc")
        self.assertEqual(items[0].gate.decision, "accept")


if __name__ == "__main__":
    unittest.main()
