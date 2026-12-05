"""5A-2d: service logs must not contain raw questions or queries."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ServiceLogSafetyTests(unittest.TestCase):
    def test_qa_question_is_hashed(self) -> None:
        text = (ROOT / "services/qa/qa_service.py").read_text(encoding="utf-8")
        self.assertIn("question_hash=", text)
        self.assertNotIn("RAG Q&A: {question}", text)

    def test_review_queries_are_hashed(self) -> None:
        text = (ROOT / "services/review/paper_assignment.py").read_text(encoding="utf-8")
        self.assertIn("search query: len=", text)
        self.assertIn("search keywords: len=", text)


if __name__ == "__main__":
    unittest.main()
