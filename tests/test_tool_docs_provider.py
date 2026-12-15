"""K2.4: independent tool_docs provider route."""

import unittest

from services.rag_engine.provider import create_app


class FakeEngine:
    def counts(self):
        return {"documents": 12, "chunks": 14}

    def search(self, query, *, top_k=8, tool_id="", tool_version=""):
        return [{"paper_id": "td_1", "path": "scanpy_pp_filter_cells.md", "title": "filter_cells",
                 "section_l1": "scanpy.pp.filter_cells", "text": "max_genes docs", "score": 0.9,
                 "source_kind": "tool_doc", "tool_id": tool_id, "tool_version": tool_version,
                 "doc_version": "1.12.6", "source_url": "https://scanpy.readthedocs.io/", "license": "BSD-3-Clause"}]


class ToolDocsProviderTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(FakeEngine())
        self.client = self.app.test_client()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["documents"], 12)

    def test_search_requires_query(self):
        response = self.client.post("/search", json={})
        self.assertEqual(response.status_code, 400)

    def test_search_passes_tool_filters(self):
        response = self.client.post("/search", json={"query": "max_genes", "filters": {"tool_id": "scanpy", "tool_version": "1.12.6"}})
        self.assertEqual(response.status_code, 200)
        hit = response.json["hits"][0]
        self.assertEqual(hit["tool_id"], "scanpy")
        self.assertEqual(hit["text"], "max_genes docs")


if __name__ == "__main__":
    unittest.main()
