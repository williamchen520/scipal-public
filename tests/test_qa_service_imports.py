"""QA service must define its logger and hashing import."""

import unittest

from services.qa import qa_service


class QaServiceImportsTest(unittest.TestCase):
    def test_logger_and_hashlib(self) -> None:
        self.assertIsNotNone(qa_service.logger)
        self.assertIsNotNone(qa_service.hashlib)


if __name__ == "__main__":
    unittest.main()
