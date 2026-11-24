"""H1 hypothesis version policy tests."""

from __future__ import annotations

import unittest

from services.hypothesis import registry


class HypothesisVersioningTests(unittest.TestCase):
    def test_content_hash_changes_with_statement(self) -> None:
        self.assertNotEqual(
            registry.content_hash("v1", "r1"),
            registry.content_hash("v2", "r1"),
        )

    def test_content_hash_is_stable(self) -> None:
        self.assertEqual(
            registry.content_hash("same", "same"),
            registry.content_hash("same", "same"),
        )


if __name__ == "__main__":
    unittest.main()
