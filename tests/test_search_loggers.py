"""Search modules must define their logger before use."""

import unittest

from services.search import agentic_search, hybrid_retriever


class SearchLoggerTest(unittest.TestCase):
    def test_loggers_exist(self) -> None:
        self.assertIsNotNone(hybrid_retriever.logger)
        self.assertIsNotNone(agentic_search.logger)


if __name__ == "__main__":
    unittest.main()
