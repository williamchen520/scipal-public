"""Literature gold coverage audit tests."""
from __future__ import annotations

import unittest

from scripts.audit_literature_gold import audit


class LiteratureGoldAuditTests(unittest.TestCase):
    def test_current_corpus_gap_is_visible(self):
        report = audit()
        current = report["current_corpus"]
        self.assertEqual(current["source"], "sag2_literature_compatible.jsonl")
        self.assertEqual(current["rows"], 80)
        self.assertEqual(current["human_reviewed"], 14)
        self.assertEqual(current["multi_hop"], 1)
        self.assertEqual(report["gaps"]["human_reviewed"], 36)
        self.assertEqual(report["gaps"]["multi_hop"], 19)
        self.assertTrue(report["human_review_required"])


if __name__ == "__main__":
    unittest.main()
