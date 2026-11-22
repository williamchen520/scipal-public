"""S2 anchor repair proposal tests."""

from __future__ import annotations

import unittest

from scripts.repair_span_anchors import propose


class RepairProposalTests(unittest.TestCase):
    def test_missing_quote_marks_stale(self) -> None:
        rows = [{"claim_id": "c1", "evidence_id": "e1", "paper_id": "p1", "node_id": "old", "quote": "missing", "anchor": None}]
        result = propose(rows, {})
        self.assertEqual(result[0]["action"], "mark_stale")

    def test_exact_text_reanchors(self) -> None:
        rows = [{"claim_id": "c1", "evidence_id": "e1", "paper_id": "p1", "node_id": "old", "quote": "same text", "anchor": None}]
        result = propose(rows, {("p1", "same text"): "new"})
        self.assertEqual(result[0]["action"], "reanchor")
        self.assertEqual(result[0]["new_node_id"], "new")

    def test_complete_anchor_is_skipped(self) -> None:
        rows = [{"claim_id": "c1", "evidence_id": "e1", "paper_id": "p1", "node_id": "ok", "quote": "x", "anchor": {"status": "complete"}}]
        self.assertEqual(propose(rows, {}), [])


if __name__ == "__main__":
    unittest.main()
