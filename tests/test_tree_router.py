"""Tree router tests."""

from __future__ import annotations

import unittest

from services.search.tree_router import TreeRouter


class _PG:
    def __init__(self):
        self.rows = []

    def execute(self, sql, params=None):
        if "parent_id IN" in sql:
            self.rows = [
                {"section_id": "c1", "paper_id": "paper", "parent_id": "r1",
                 "title": "Results", "depth": 2, "path": "Results › Results"},
                {"section_id": "c2", "paper_id": "paper", "parent_id": "r1",
                 "title": "Methods", "depth": 2, "path": "Results › Methods"},
            ]
        else:
            self.rows = [
                {"section_id": "r1", "paper_id": "paper", "title": "Results",
                 "depth": 1, "path": "Results"},
            ]
        return self

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class TreeRouterTests(unittest.TestCase):
    def test_beam_expands_relevant_child(self) -> None:
        def fake_summary(query, top_k, paper_id):
            return [
                {"section_id": "c1", "distance": 0.1},
                {"section_id": "c2", "distance": 0.8},
            ]

        results = TreeRouter(summary_search=fake_summary, conn_factory=_PG).search(
            "response rate", ["paper"], beam=2, depth=2
        )
        ids = {item["section_id"] for item in results}
        self.assertIn("c1", ids)
        self.assertIn("r1", ids)


if __name__ == "__main__":
    unittest.main()
