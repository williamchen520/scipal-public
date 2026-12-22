"""SAG2 PostgreSQL lexical baseline metric tests."""
from __future__ import annotations

import unittest

from eval.sag2_fts_eval import metrics, paragraph_ids


class Sag2FtsEvalTests(unittest.TestCase):
    def test_paragraph_ids_drop_sentence_suffix(self):
        self.assertEqual(
            paragraph_ids(["paper_PMC1_para_00001_sent_002", "paper_PMC2_para_3_sent_001"]),
            {"paper_PMC1_para_00001", "paper_PMC2_para_3"},
        )

    def test_metrics_reward_top_ranked_gold(self):
        result = metrics({"p1", "p2"}, ["p1", "x", "p2"], top_k=3)
        self.assertEqual(result["recall"], 1.0)
        self.assertEqual(result["mrr"], 1.0)
        self.assertEqual(result["hit_rank"], 1)
        self.assertGreater(result["ndcg"], 0.0)


if __name__ == "__main__":
    unittest.main()
