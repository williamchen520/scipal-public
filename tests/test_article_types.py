"""Canonical article-type mapping."""

import unittest

from services.papers.article_types import (
    canonical_article_type,
    is_evidence_type,
    is_low_evidence_type,
)
from services.review.models import ConfidenceLevel, EvidenceCard, EvidenceType
from services.review.review_generator import ReviewGenerator


class ArticleTypesTest(unittest.TestCase):
    def test_jats_types(self) -> None:
        self.assertEqual(canonical_article_type("research-article"), "research")
        self.assertEqual(canonical_article_type("review-article"), "review")
        self.assertEqual(canonical_article_type("systematic-review"), "systematic_review")
        self.assertEqual(canonical_article_type("correction"), "correction")

    def test_excluded_types(self) -> None:
        self.assertFalse(is_evidence_type("editorial"))
        self.assertFalse(is_evidence_type("correction"))
        self.assertTrue(is_low_evidence_type("case-report"))
        self.assertTrue(is_low_evidence_type("brief-report"))
        self.assertFalse(is_low_evidence_type("research-article"))
        self.assertTrue(is_evidence_type("review-article"))
        self.assertTrue(is_evidence_type("research-article"))

    def test_legacy_j_is_evidence(self) -> None:
        self.assertEqual(canonical_article_type("J"), "journal_article")
        self.assertTrue(is_evidence_type("J"))

    def test_type_confidence(self) -> None:
        def card(paper_type: str, confidence: float = 1.0) -> EvidenceCard:
            return EvidenceCard(
                evidence_id="ev_1",
                paper_id="paper_1",
                para_id="para_1",
                content="x",
                evidence_type=EvidenceType.FACT,
                paper_type=paper_type,
                confidence=confidence,
            )

        abstract = card("abstract")
        review = card("review", 0.8)
        ReviewGenerator(llm_client=None, retriever=None)._apply_type_confidence([abstract, review])
        self.assertEqual(abstract.confidence, 0.5)
        self.assertEqual(abstract.confidence_level, ConfidenceLevel.LOW)
        self.assertAlmostEqual(review.confidence, 0.9)
        case = card("case_report")
        ReviewGenerator(llm_client=None, retriever=None)._apply_type_confidence([case])
        self.assertEqual(case.confidence, 0.6)
        self.assertEqual(case.confidence_level, ConfidenceLevel.LOW)


if __name__ == "__main__":
    unittest.main()
