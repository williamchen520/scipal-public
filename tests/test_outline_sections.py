"""Flat FACT outlines must split into topic sections."""

import unittest

from services.review.models import EvidenceCard, EvidenceType
from services.review.outline_generator import OutlineGenerator


class OutlineSectionsTest(unittest.TestCase):
    def test_single_fact_group_is_split(self) -> None:
        cards = [
            EvidenceCard(
                evidence_id=f"ev_{i}",
                paper_id=f"paper_{i}",
                para_id=f"para_{i}",
                section_l1=f"{i + 1}. Topic {i}",
                evidence_type=EvidenceType.FACT,
                content=f"evidence {i}",
            )
            for i in range(8)
        ]
        outline = OutlineGenerator()._generate_rule_based("topic", cards)
        self.assertGreaterEqual(len(outline.sections), 2)
        assigned = [
            evidence_id
            for section in outline.sections
            for evidence_id in section.assigned_evidence_ids
        ]
        self.assertCountEqual(assigned, [card.evidence_id for card in cards])


if __name__ == "__main__":
    unittest.main()
