"""Schema parity guard tests."""

from __future__ import annotations

import unittest

from scripts.check_schema_parity import compare_columns


class SchemaParityTests(unittest.TestCase):
    def test_shared_columns_match(self) -> None:
        result = compare_columns(
            {"claim_card_evidence": {"claim_id", "corpus_snapshot_id"}},
            {"claim_card_evidence": {"claim_id", "corpus_snapshot_id", "workspace_id"}},
        )
        self.assertTrue(result["ok"])

    def test_missing_tenant_column_is_flagged(self) -> None:
        result = compare_columns(
            {"claim_card_evidence": {"claim_id", "corpus_snapshot_id"}},
            {"claim_card_evidence": {"claim_id"}},
        )
        self.assertFalse(result["ok"])
        self.assertEqual(result["issues"][0]["missing_in_tenant"], ["corpus_snapshot_id"])


if __name__ == "__main__":
    unittest.main()
