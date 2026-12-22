"""Removable SAG2 retriever plugin tests."""
from __future__ import annotations

import unittest

from plugins.adapters.retriever_sag2_hybrid import SAG2HybridRetriever
from services.search.sag2_expansion import Sag2Config


class _FakeHybrid:
    def __init__(self):
        self.queries: list[str] = []

    def search(self, query, **kwargs):
        self.queries.append(query)
        if len(self.queries) == 1:
            rows = [{"para_id": "p1", "paper_id": "paper1",
                     "text": "alpha beta", "rrf_score": 1.0}]
        else:
            rows = [{"para_id": "p2", "paper_id": "paper2",
                     "text": "beta epsilon", "rrf_score": 2.0}]
        return {"results": rows}


class Sag2PluginTests(unittest.TestCase):
    def test_plugin_is_registered_as_retriever(self):
        from services.plugins import PluginRegistry

        registry = PluginRegistry().load()
        manifest = registry.get("retriever-sag2-hybrid")
        self.assertEqual(manifest.port, "retriever")
        self.assertIn("sag2", manifest.entrypoint)

    def test_plugin_returns_retriever_candidates_and_expands(self):
        fake = _FakeHybrid()
        adapter = SAG2HybridRetriever(
            searcher=fake,
            config=Sag2Config(
                initial_pool=10, protected_top=1, seed_count=1,
                activated_terms=2, rounds=1, final_pool=10,
            ),
        )
        candidates = adapter.retrieve(
            "alpha", corpus=["paper1", "paper2"], top_k=5,
        )
        self.assertEqual([item.node_id for item in candidates], ["p1", "p2"])
        self.assertGreaterEqual(len(fake.queries), 2)
        self.assertTrue(any(query != "alpha" for query in fake.queries))


if __name__ == "__main__":
    unittest.main()
