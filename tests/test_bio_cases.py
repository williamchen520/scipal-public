"""B8: plan hash and task graph validation."""

from __future__ import annotations

import unittest

from services.runtime.bio_cases import BioCaseError, plan_hash, validate_graph


class BioCaseGraphTest(unittest.TestCase):
    def test_plan_hash_is_deterministic_and_key_order_independent(self):
        graph = {"nodes": [{"node_id": "qc"}], "edges": []}
        self.assertEqual(plan_hash(graph), plan_hash({"edges": [], "nodes": [{"node_id": "qc"}]}))
        changed = {"nodes": [{"node_id": "qc", "parameters": {"x": 1}}], "edges": []}
        self.assertNotEqual(plan_hash(graph), plan_hash(changed))

    def test_graph_rejects_duplicate_and_dangling_edges(self):
        with self.assertRaises(BioCaseError):
            validate_graph({"nodes": [{"node_id": "a"}, {"node_id": "a"}], "edges": []})
        with self.assertRaises(BioCaseError):
            validate_graph({"nodes": [{"node_id": "a"}], "edges": [{"from": "a", "to": "missing"}]})

    def test_graph_requires_node_id(self):
        with self.assertRaises(BioCaseError):
            validate_graph({"nodes": [{"kind": "tool_call"}], "edges": []})


if __name__ == "__main__":
    unittest.main()
