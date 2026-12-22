"""SAG2 legacy gold ID normalization tests."""
from __future__ import annotations

import unittest

from scripts.remap_sag2_gold import map_rows, normalize_evidence_id, normalize_paper_id


class Sag2GoldRemapTests(unittest.TestCase):
    def test_normalizes_legacy_and_current_ids(self):
        self.assertEqual(
            normalize_paper_id("paper_PMC12707946_2d3bcc67_xml"),
            "paper_PMC12707946",
        )
        self.assertEqual(
            normalize_evidence_id("para_paper_PMC12707946_2d3bcc67_0008_sent_001"),
            "paper_PMC12707946_para_0008_sent_001",
        )
        self.assertEqual(
            normalize_evidence_id("paper_PMC13612816_4ecbe955_xml_para_00000_sent_002"),
            "paper_PMC13612816_para_00000_sent_002",
        )

    def test_map_rows_preserves_original_evidence(self):
        rows = [{
            "id": "q001",
            "paper_ids": ["paper_PMC12707946_2d3bcc67"],
            "evidence": ["para_paper_PMC12707946_2d3bcc67_0008_sent_001"],
        }]
        mapped = map_rows(rows)
        self.assertEqual(mapped[0]["paper_ids"], ["paper_PMC12707946"])
        self.assertEqual(
            mapped[0]["evidence"],
            ["paper_PMC12707946_para_0008_sent_001"],
        )
        self.assertEqual(
            mapped[0]["original_evidence"],
            ["para_paper_PMC12707946_2d3bcc67_0008_sent_001"],
        )


if __name__ == "__main__":
    unittest.main()
