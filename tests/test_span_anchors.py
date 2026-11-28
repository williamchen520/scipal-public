"""S2 span-anchor tests."""

from __future__ import annotations

import unittest

from services.evidence.anchors import anchor_from_row, attach_anchors
from scripts.check_span_anchors import summarize


class SpanAnchorTests(unittest.TestCase):
    def test_complete_char_anchor(self) -> None:
        row = anchor_from_row({"sentence_id": "s1", "page": None, "bbox": None, "char_start": 1, "char_end": 5})
        self.assertEqual(row["status"], "complete")

    def test_missing_anchor(self) -> None:
        row = anchor_from_row({"sentence_id": "s1"})
        self.assertEqual(row["status"], "missing")

    def test_attach_sets_anchor_none_when_absent(self) -> None:
        rows = attach_anchors([{"node_id": "s1", "node_type": "sentence"}], dsn="")
        self.assertIn("anchor", rows[0])

    def test_summary_counts_missing(self) -> None:
        result = summarize([
            {"node_id": "s1", "anchor": {"status": "complete"}},
            {"node_id": "s2", "anchor": {"status": "missing"}},
            {"node_id": "s3"},
        ])
        self.assertEqual(result["evidence"], 3)
        self.assertEqual(result["missing"], 2)


if __name__ == "__main__":
    unittest.main()
