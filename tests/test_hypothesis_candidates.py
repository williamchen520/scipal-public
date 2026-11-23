"""S7-B candidate extraction tests."""

from __future__ import annotations

import unittest

from services.hypothesis.candidates import extract_candidates


class CandidateExtractionTests(unittest.TestCase):
    def test_extract_and_dedupe(self) -> None:
        result = {
            "evidence": [
                {"paper": {"paper_id": "p1"}, "highlight": [{"sentence_id": "s1"}, {"sentence_id": "s1"}]},
                {"paper": {"paper_id": "p2"}, "highlight": [{"sentence_id": "s2"}]},
            ]
        }
        rows = extract_candidates(result)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["paper_id"], "p1")
        self.assertEqual(rows[1]["sentence_id"], "s2")


if __name__ == "__main__":
    unittest.main()
