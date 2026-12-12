"""Review render/retrieval modules must define their runtime names."""

import unittest

from services.review import review_render
from services.search import unified_retriever


class ReviewImportsTest(unittest.TestCase):
    def test_logger_exists(self) -> None:
        self.assertIsNotNone(unified_retriever.logger)

    def test_sentence_status_is_imported(self) -> None:
        self.assertIsNotNone(review_render.SentenceStatus)


if __name__ == "__main__":
    unittest.main()
