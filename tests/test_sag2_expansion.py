"""SAG2-style bounded expansion tests."""
from __future__ import annotations

import unittest

from services.search.sag2_expansion import (
    Sag2Candidate,
    Sag2Config,
    expand_candidates,
    extract_terms,
)


class Sag2ExpansionTests(unittest.TestCase):
    def test_terms_exclude_query_and_stopwords(self):
        terms = extract_terms(
            ["The study beta and gamma in patients."],
            "What does the study show?",
            2,
        )
        self.assertEqual(terms, ["beta", "gamma"])

    def test_two_round_expansion_records_provenance(self):
        initial = [
            Sag2Candidate("a", "alpha beta", score=10.0),
            Sag2Candidate("b", "gamma delta", score=9.0),
        ]
        calls: list[list[str]] = []

        def retrieve(query: str, terms: list[str], top_k: int):
            calls.append(terms)
            if len(calls) == 1:
                return [Sag2Candidate("c", "beta epsilon", score=15.0)]
            return [Sag2Candidate("d", "epsilon zeta", score=4.0)]

        result = expand_candidates(
            "alpha?",
            initial,
            retrieve,
            config=Sag2Config(
                initial_pool=10, protected_top=1, seed_count=1,
                activated_terms=2, rounds=2, final_pool=10,
            ),
        )
        ids = [candidate.id for candidate in result.candidates]
        self.assertIn("a", result.protected_ids)
        self.assertIn("c", ids)
        self.assertIn("d", ids)
        self.assertEqual(result.rounds_used, 2)
        self.assertEqual(len(result.activated_terms), 2)
        self.assertEqual(result.provenance["c"]["round"], 1)
        self.assertEqual(result.provenance["c"]["expanded_from"], ["a"])
        self.assertEqual(result.provenance["d"]["round"], 2)

    def test_final_pool_keeps_protected_and_merges_duplicates(self):
        initial = [
            Sag2Candidate("a", "alpha", score=5.0),
            Sag2Candidate("b", "beta", score=4.0),
            Sag2Candidate("c", "gamma", score=3.0),
            Sag2Candidate("d", "delta", score=2.0),
        ]
        result = expand_candidates(
            "alpha",
            initial,
            lambda query, terms, top_k: [Sag2Candidate("a", "alpha", score=9.0)],
            config=Sag2Config(
                initial_pool=10, protected_top=2, seed_count=2,
                activated_terms=1, rounds=1, final_pool=3,
            ),
        )
        ids = [candidate.id for candidate in result.candidates]
        self.assertEqual(len(ids), 3)
        self.assertEqual(set(ids), {"a", "b", "c"})
        self.assertEqual(ids.count("a"), 1)


if __name__ == "__main__":
    unittest.main()
