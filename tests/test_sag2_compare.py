"""SAG2 comparison runner metric tests."""
from __future__ import annotations

import unittest

from eval.sag2_compare import evaluate_system, evidence_sentence_ids, row_metrics


class Sag2CompareTests(unittest.TestCase):
    def test_evidence_ids_are_deduplicated(self):
        ids = evidence_sentence_ids([
            {"highlight": [{"sentence_id": "s1"}, {"sentence_id": "s2"}]},
            {"highlight": [{"sentence_id": "s1"}]},
        ])
        self.assertEqual(ids, ["s1", "s2"])

    def test_row_metrics_and_system_summary(self):
        result = row_metrics({"s1"}, ["s2", "s1"], top_k=2)
        self.assertEqual(result["recall"], 1.0)
        self.assertEqual(result["mrr"], 0.5)
        system = evaluate_system(
            [{"id": "q1", "question": "Q?", "evidence": ["s1"]}],
            lambda query: {"evidence": [{"highlight": [{"sentence_id": "s1"}]}]},
            top_k=1,
        )
        self.assertEqual(system["summary"]["questions"], 1)
        self.assertEqual(system["summary"]["recall@1"], 1.0)


if __name__ == "__main__":
    unittest.main()
