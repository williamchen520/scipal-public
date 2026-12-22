"""SAG2 provenance and entity-guard tests."""
from __future__ import annotations

import unittest

from services.search.sag2_provenance import validate_sag2_evidence


def _item(round_value: int = 0) -> dict:
    return {
        "paper_id": "paper_PMC1",
        "para_id": "paper_PMC1_para_1",
        "source_kind": "literature",
        "text": "alpha beta",
        "highlight": [{"sentence_id": "paper_PMC1_para_1_sent_001"}],
        "sag2": {
            "round": round_value,
            "expanded_from": ["seed"] if round_value else [],
            "activated_terms": ["beta"] if round_value else [],
        },
    }


class Sag2ProvenanceTests(unittest.TestCase):
    def test_valid_evidence_passes(self):
        result = validate_sag2_evidence(
            [_item()],
            guard_fn=lambda text: {"ambiguous": 0, "unknown_ratio": 0.0},
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["guard_checked"], 1)

    def test_missing_citation_and_paper_provenance_fail(self):
        item = _item()
        item["paper_id"] = ""
        item["highlight"] = []
        result = validate_sag2_evidence([item])
        codes = {issue["code"] for issue in result["issues"]}
        self.assertIn("paper_id_missing", codes)
        self.assertIn("citation_missing", codes)

    def test_citation_mismatch_and_ambiguous_entity_are_reported(self):
        item = _item()
        item["highlight"] = [{"sentence_id": "paper_OTHER_para_1_sent_001"}]
        result = validate_sag2_evidence(
            [item],
            guard_fn=lambda text: {"ambiguous": ["TP53"], "unknown_ratio": 0.0},
        )
        codes = {issue["code"] for issue in result["issues"]}
        self.assertIn("citation_paper_mismatch", codes)
        self.assertIn("entity_ambiguous", codes)

    def test_expanded_round_requires_seed_provenance(self):
        item = _item(round_value=1)
        item["sag2"]["expanded_from"] = []
        item["sag2"]["activated_terms"] = []
        result = validate_sag2_evidence([item])
        codes = {issue["code"] for issue in result["issues"]}
        self.assertIn("expanded_from_missing", codes)
        self.assertIn("activated_terms_missing", codes)


if __name__ == "__main__":
    unittest.main()
