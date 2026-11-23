"""S7-B candidate extraction tests."""

from __future__ import annotations

import unittest

from services.hypothesis.candidates import classify_relation, extract_candidates, is_relevant


class CandidateExtractionTests(unittest.TestCase):
    def test_relation_is_conservative(self) -> None:
        statement = "TP5 aggregation promotes neurodegeneration"
        self.assertEqual(classify_relation(statement, "TP5 aggregation supports neurodegeneration"), "supports")
        self.assertEqual(classify_relation(statement, "TP5 aggregation contradicts neurodegeneration"), "opposes")
        self.assertEqual(classify_relation(statement, "TP5 aggregation is measured in vitro"), "neutral")
        self.assertEqual(
            classify_relation("TP5 prion-like spread promotes neurodegeneration", "strong support for prion\u2011like spread"),
            "supports",
        )

    def test_relevance_filter_drops_off_topic(self) -> None:
        result = {
            "evidence": [
                {"paper": {"paper_id": "p1"}, "text": "prion aggregation neurodegeneration", "highlight": [{"sentence_id": "s1", "text": "prion aggregation"}]},
                {"paper": {"paper_id": "p2"}, "text": "Driving circular tourism pathways", "highlight": [{"sentence_id": "s2", "text": "See Fig."}]},
            ]
        }
        rows = extract_candidates(result, query="TP5 aggregation prion-like spread neurodegeneration")
        self.assertEqual([row["paper_id"] for row in rows], ["p1"])

    def test_max_per_paper(self) -> None:
        result = {"evidence": [{"paper": {"paper_id": "p1"}, "text": "prion aggregation", "highlight": [{"sentence_id": "s1", "text": "prion aggregation"}, {"sentence_id": "s2", "text": "prion spread"}]}]}
        rows = extract_candidates(result, query="prion aggregation spread", max_per_paper=1)
        self.assertEqual(len(rows), 1)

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
