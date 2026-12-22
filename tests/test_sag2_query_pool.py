"""SAG2 literature query-pool tests."""
from __future__ import annotations

import unittest

from scripts.build_sag2_literature_pool import build_pool, query_class, review_status


class Sag2QueryPoolTests(unittest.TestCase):
    def test_query_classes_and_review_status(self):
        self.assertEqual(query_class("multi_hop"), "multi_hop")
        self.assertEqual(query_class("refusal"), "no_answer")
        self.assertEqual(query_class("auto"), "auto_candidate")
        self.assertEqual(query_class("factual"), "single_hop")
        self.assertEqual(review_status("auto"), "auto_candidate")
        self.assertEqual(review_status("factual"), "curated")

    def test_pool_normalizes_and_rejects_invalid_rows(self):
        rows = [
            {"id": "q1", "question": "What is X?", "evidence": ["e1"], "category": "factual"},
            {"id": "q2", "question": "How does X relate to Y?", "evidence": ["e2", "e3"],
             "category": "multi_hop"},
        ]
        pool, summary = build_pool(rows)
        self.assertEqual(summary["queries"], 2)
        self.assertEqual(summary["query_classes"]["single_hop"], 1)
        self.assertEqual(summary["query_classes"]["multi_hop"], 1)
        self.assertEqual(pool[0]["review_status"], "curated")
        with self.assertRaises(ValueError):
            build_pool([{"id": "q1", "question": "missing evidence"}])
        with self.assertRaises(ValueError):
            build_pool([rows[0], rows[0]])


if __name__ == "__main__":
    unittest.main()
