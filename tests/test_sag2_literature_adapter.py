"""SAG2 literature evidence adapter tests."""
from __future__ import annotations

import unittest

from services.search.sag2_expansion import Sag2Config
from services.search.sag2_literature_adapter import (
    candidate_from_evidence,
    evidence_from_candidate,
    expand_literature,
)


def _evidence(para_id: str, paper_id: str, text: str, score: float) -> dict:
    return {
        "paper_id": paper_id,
        "para_id": para_id,
        "text": text,
        "section_path": ["Results"],
        "highlight": [
            {"sentence_id": f"{para_id}_sent_001", "score": score},
            {"sentence_id": f"{para_id}_sent_002", "score": score / 2},
        ],
        "paragraph_details": [{
            "para_id": para_id,
            "sentence_ids": [f"{para_id}_sent_001", f"{para_id}_sent_002"],
            "text": text,
        }],
    }


class Sag2LiteratureAdapterTests(unittest.TestCase):
    def test_round_trip_preserves_provenance(self):
        item = _evidence("paper_PMC1_para_1", "paper_PMC1", "alpha beta", 0.8)
        candidate = candidate_from_evidence(item)
        self.assertEqual(candidate.id, "paper_PMC1_para_1")
        self.assertEqual(candidate.metadata["paper_id"], "paper_PMC1")
        self.assertEqual(candidate.metadata["section_path"], ["Results"])
        evidence = evidence_from_candidate(candidate)
        self.assertEqual(evidence["paper_id"], "paper_PMC1")
        self.assertEqual(evidence["para_id"], "paper_PMC1_para_1")
        self.assertEqual(evidence["section_path"], ["Results"])
        self.assertEqual(
            [item["sentence_id"] for item in evidence["highlight"]],
            ["paper_PMC1_para_1_sent_001", "paper_PMC1_para_1_sent_002"],
        )
        self.assertEqual(evidence["source_kind"], "literature")

    def test_expansion_returns_literature_evidence_with_rounds(self):
        queries: list[str] = []

        def search_fn(query: str, top_k: int):
            queries.append(query)
            if len(queries) == 1:
                return [_evidence("paper_PMC2_para_1", "paper_PMC2", "beta epsilon", 2.0)]
            return [_evidence("paper_PMC3_para_1", "paper_PMC3", "epsilon zeta", 1.5)]

        result, evidence = expand_literature(
            "alpha?",
            [_evidence("paper_PMC1_para_1", "paper_PMC1", "alpha beta", 1.0)],
            search_fn,
            config=Sag2Config(
                initial_pool=10, protected_top=1, seed_count=1,
                activated_terms=2, rounds=2, final_pool=10,
            ),
        )
        self.assertEqual(result.rounds_used, 2)
        self.assertTrue(all(query.startswith("alpha?") for query in queries))
        by_para = {item["para_id"]: item for item in evidence}
        self.assertIn("paper_PMC2_para_1", by_para)
        self.assertIn("paper_PMC3_para_1", by_para)
        self.assertEqual(by_para["paper_PMC2_para_1"]["sag2"]["round"], 1)
        self.assertEqual(by_para["paper_PMC2_para_1"]["paper_id"], "paper_PMC2")


if __name__ == "__main__":
    unittest.main()
