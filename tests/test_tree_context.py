"""Tree context builder tests."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.search.tree_context import TreeContextBuilder
from tests.support.context_conn import ContextReadConnection


def make_conn(*, with_papers=False):
    sections = [
        {
            "section_id": "sec",
            "paper_id": "paper",
            "parent_id": None,
            "level": 1,
            "title": "Results",
            "seq": 1,
            "path": "Intro › Results",
            "depth": 2,
        }
    ]
    paragraphs = [
        {
            "para_id": "p1",
            "paper_id": "paper",
            "section_id": "sec",
            "text": "Response rate was 42%.",
            "sequence": 1,
            "page": 3,
        },
        {
            "para_id": "p2",
            "paper_id": "paper",
            "section_id": "sec",
            "text": "Toxicity was mild.",
            "sequence": 2,
            "page": 3,
        },
    ]
    sentences = [
        {
            "sentence_id": "s1",
            "para_id": "p1",
            "text": "Response rate was 42%.",
            "sequence": 1,
            "page": 3,
        },
        {
            "sentence_id": "s2",
            "para_id": "p2",
            "text": "Toxicity was mild.",
            "sequence": 1,
            "page": 3,
        },
    ]
    return ContextReadConnection(
        sections=sections, paragraphs=paragraphs, sentences=sentences
    )


class TreeContextTests(unittest.TestCase):
    def test_build(self) -> None:
        conn = make_conn()
        contexts = TreeContextBuilder(
            Path("unused.db"), conn_factory=lambda: conn
        ).build(
            [{"para_id": "p1", "rerank_score": 0.9}],
            "response rate",
            token_budget=200,
        )
        self.assertEqual(len(contexts), 1)
        self.assertEqual(contexts[0]["section_id"], "sec")
        self.assertEqual(contexts[0]["matched_sentences"][0]["sentence_id"], "s1")
        self.assertIn("tokens", contexts[0])

    def test_anchor_preserving(self) -> None:
        conn = make_conn()
        contexts = TreeContextBuilder(
            Path("unused.db"), conn_factory=lambda: conn
        ).build_anchor_preserving(
            [{"para_id": "p1", "rerank_score": 0.9}],
            "response",
            token_budget=200,
        )
        self.assertEqual(len(contexts), 1)
        self.assertEqual(contexts[0]["mode"], "anchor_tree")
        self.assertEqual(len(contexts[0]["matched_sentences"]), 1)
        self.assertGreaterEqual(len(contexts[0]["paragraphs"]), 2)


if __name__ == "__main__":
    unittest.main()
