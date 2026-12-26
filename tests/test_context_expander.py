"""ContextExpander: section path + sentence highlight."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.search.context_expander import ContextExpander
from tests.support.context_conn import ContextReadConnection


def make_conn() -> ContextReadConnection:
    return ContextReadConnection(
        sections=[
            {
                "section_id": "s1",
                "paper_id": "p1",
                "parent_id": None,
                "level": 1,
                "title": "Results",
                "seq": 1,
                "path": "1",
                "depth": 1,
            },
            {
                "section_id": "s2",
                "paper_id": "p1",
                "parent_id": "s1",
                "level": 2,
                "title": "Efficacy",
                "seq": 2,
                "path": "1.1",
                "depth": 2,
            },
        ],
        paragraphs=[
            {
                "para_id": "para1",
                "paper_id": "p1",
                "section_id": "s2",
                "text": "First sentence. Second sentence about response.",
                "sequence": 1,
                "page": 3,
                "section_level1": None,
                "section_level2": None,
                "section_level3": None,
            }
        ],
        sentences=[
            {
                "sentence_id": "sent1",
                "para_id": "para1",
                "text": "First sentence.",
                "sequence": 1,
                "page": 3,
                "bbox": "1,2,3,4",
                "section_id": "s2",
                "char_start": 0,
                "char_end": 15,
            },
            {
                "sentence_id": "sent2",
                "para_id": "para1",
                "text": "Second sentence about response.",
                "sequence": 2,
                "page": 3,
                "bbox": "5,6,7,8",
                "section_id": "s2",
                "char_start": 16,
                "char_end": 47,
            },
        ],
    )


class ContextExpanderTests(unittest.TestCase):
    def test_section_path_and_highlight(self) -> None:
        expander = ContextExpander(Path("unused.db"), conn=make_conn())
        units = expander.expand(
            [{"para_id": "para1", "score": 1.0}],
            query="response",
            max_parents=1,
        )
        self.assertEqual(len(units), 1)
        self.assertEqual(units[0]["section_path"], ["Results", "Efficacy"])
        self.assertEqual(units[0]["matched_sentences"][0]["sentence_id"], "sent2")
        self.assertIn("►Second sentence about response.◄", units[0]["text"])

    def test_window_mode(self) -> None:
        expander = ContextExpander(Path("unused.db"), conn=make_conn())
        units = expander.expand(
            [{"para_id": "para1", "score": 1.0}],
            mode="window",
            max_parents=1,
        )
        self.assertEqual(units[0]["mode"], "window")
        self.assertEqual(units[0]["section_path"], ["Results", "Efficacy"])


if __name__ == "__main__":
    unittest.main()
