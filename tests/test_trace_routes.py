"""Sentence trace API (JSON + image 404 path)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from flask import Flask

from routes.papers_actions import build_papers_actions_blueprint
from tests.support.paper_memory import MemoryPaperStore, register_paper


class TraceRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        (root / "documents").mkdir()
        self.db = root / "research.db"
        register_paper("p1", "a.pdf", db_path=self.db)

        def fake_trace(paper_id, sentence_id):
            if sentence_id != "sent1":
                return None
            return {
                "paper_id": paper_id,
                "title": "T",
                "sentence_id": sentence_id,
                "sentence": "See Fig. 1.",
                "page": 2,
                "bbox": "10,20,100,40",
                "section_path": ["Intro"],
                "links": [{"target_type": "figure", "detail": {"fig_number": "Fig 1"}}],
                "pdf_url": "/api/papers/p1/pdf",
            }

        app = Flask(__name__)
        app.register_blueprint(
            build_papers_actions_blueprint(
                db_path=self.db,
                project_root=root,
                get_task_manager=lambda: None,
                log=app.logger,
                paper_store=MemoryPaperStore(self.db),
                trace_payload=fake_trace,
            )
        )
        self.client = app.test_client()

    def test_trace_json(self) -> None:
        response = self.client.get("/api/papers/p1/trace?sentence_id=sent1")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["page"], 2)
        self.assertEqual(body["bbox"], "10,20,100,40")
        self.assertEqual(body["section_path"], ["Intro"])
        self.assertEqual(len(body["links"]), 1)
        self.assertEqual(body["links"][0]["detail"]["fig_number"], "Fig 1")

    def test_trace_requires_sentence_id(self) -> None:
        self.assertEqual(self.client.get("/api/papers/p1/trace").status_code, 400)

    def test_trace_unknown_sentence(self) -> None:
        self.assertEqual(
            self.client.get("/api/papers/p1/trace?sentence_id=nope").status_code, 404
        )

    def test_trace_png_without_pdf(self) -> None:
        self.assertEqual(
            self.client.get("/api/papers/p1/trace.png?sentence_id=sent1").status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
