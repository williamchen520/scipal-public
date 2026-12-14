"""Structured references must use the real paper title."""

import unittest
from types import SimpleNamespace

from services.review.citation_formatter import PaperMetadata
from services.review.review_render import ReviewRenderMixin


class ReviewReferenceTitleTest(unittest.TestCase):
    def test_metadata_title_wins(self) -> None:
        card = SimpleNamespace(paper_id="paper_1", paper_title="", section_l1="Intro")
        meta = PaperMetadata(
            paper_id="paper_1",
            title="Real Paper Title",
            authors="A. Author",
            journal="Journal",
            year=2026,
        )
        refs = ReviewRenderMixin()._build_references([card], {"paper_1": meta})
        self.assertEqual(refs[0]["title"], "Real Paper Title")


if __name__ == "__main__":
    unittest.main()
