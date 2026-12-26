"""search_papers fallback when the index has no ``papers`` collection."""

from __future__ import annotations

import unittest

from services.search.hybrid_search import HybridSearch


def make_search():
    search = object.__new__(HybridSearch)
    search.paper_collection = None
    search._paper_row = lambda paper_id: {
        "p1": {"paper_id": "p1", "title": "Paper one", "authors": "A", "journal": "J", "year": "2026"},
        "p2": {"paper_id": "p2", "title": "Paper two", "authors": "B", "journal": "J", "year": "2025"},
    }[paper_id]
    search.vector_search = lambda query, top_k=10: [{"paper_id": "p1", "score": 0.8}]
    search.fts_search = lambda query, top_k=10: [
        {"paper_id": "p1", "score": 0.6},
        {"paper_id": "p2", "score": 0.5},
    ]
    return search


class PaperFallbackTests(unittest.TestCase):
    def test_fallback_ranks_by_best_paragraph_score(self) -> None:
        results = make_search().search_papers("anything", top_k=2)
        self.assertEqual([item["paper_id"] for item in results], ["p1", "p2"])
        self.assertAlmostEqual(results[0]["score"], 0.8)

    def test_fallback_respects_top_k(self) -> None:
        self.assertEqual(len(make_search().search_papers("anything", top_k=1)), 1)

    def test_fallback_returns_empty_on_search_error(self) -> None:
        search = make_search()
        search.vector_search = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("boom"))
        search.fts_search = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("boom"))
        self.assertEqual(search.search_papers("anything", top_k=2), [])


if __name__ == "__main__":
    unittest.main()
