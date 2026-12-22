"""Hybrid SAG2 feature-flag tests."""
from __future__ import annotations

import unittest

from services.search.sag2_expansion import Sag2Config
from services.search.sag2_hybrid import HybridSag2Retriever, sag2_literature_enabled


def _evidence(para_id: str, paper_id: str, text: str, score: float) -> dict:
    return {
        "paper_id": paper_id,
        "para_id": para_id,
        "text": text,
        "section_path": [],
        "highlight": [{"sentence_id": f"{para_id}_sent_001", "score": score}],
        "paragraph_details": [],
    }


class Sag2HybridTests(unittest.TestCase):
    def test_flag_is_disabled_by_default(self):
        self.assertFalse(sag2_literature_enabled({}))
        self.assertTrue(sag2_literature_enabled({"SCIPAL_SAG2_LITERATURE_MODE": "1"}))

    def test_disabled_path_calls_base_search_only(self):
        calls: list[str] = []

        def search_fn(query: str, top_k: int):
            calls.append(query)
            return [_evidence("p1", "paper1", "alpha", 1.0)]

        result = HybridSag2Retriever(search_fn, enabled=False).retrieve("alpha", top_k=3)
        self.assertEqual(calls, ["alpha"])
        self.assertFalse(result["retrieval"]["sag2"])
        self.assertEqual(result["retrieval"]["backend"], "hybrid")

    def test_enabled_path_returns_sag2_evidence(self):
        calls: list[str] = []

        def search_fn(query: str, top_k: int):
            calls.append(query)
            if query == "alpha":
                return [_evidence("p1", "paper1", "alpha beta", 1.0)]
            return [_evidence("p2", "paper2", "beta epsilon", 2.0)]

        result = HybridSag2Retriever(
            search_fn,
            enabled=True,
            config=Sag2Config(
                initial_pool=10, protected_top=1, seed_count=1,
                activated_terms=2, rounds=1, final_pool=10,
            ),
        ).retrieve("alpha", top_k=3)
        self.assertGreaterEqual(len(calls), 2)
        self.assertTrue(result["retrieval"]["sag2"])
        self.assertEqual(result["retrieval"]["backend"], "hybrid_sag2")
        self.assertEqual([item["para_id"] for item in result["evidence"]],
                         ["p1", "p2"])


if __name__ == "__main__":
    unittest.main()
