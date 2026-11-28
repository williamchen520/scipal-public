"""S7-A hypothesis registry helpers."""

from __future__ import annotations

import unittest

from services.hypothesis.registry import ASSESSMENT_STATUS, RELATIONS, content_hash


class HypothesisRegistryTests(unittest.TestCase):
    def test_relations(self) -> None:
        self.assertEqual(RELATIONS, {"supports", "opposes", "neutral"})

    def test_assessment_status(self) -> None:
        self.assertIn("working_inconclusive", ASSESSMENT_STATUS)
        self.assertNotIn("consensus_supported", ASSESSMENT_STATUS)

    def test_content_hash_changes_with_version(self) -> None:
        self.assertNotEqual(content_hash("a", ""), content_hash("a", "b"))


if __name__ == "__main__":
    unittest.main()
