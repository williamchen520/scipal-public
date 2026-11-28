"""S4 evidence aggregation tests."""

from __future__ import annotations

import unittest

from services.evidence.aggregator import aggregate, relation_bucket


class AggregatorTests(unittest.TestCase):
    def test_relation_bucket(self) -> None:
        self.assertEqual(relation_bucket("supports"), "support")
        self.assertEqual(relation_bucket("refutes"), "oppose")
        self.assertEqual(relation_bucket("mixed"), "neutral")
        self.assertEqual(relation_bucket("other"), "unknown")

    def test_snapshot_is_reported(self) -> None:
        rows = [
            {"claim_id": "c1", "relation": "supports", "strength": 1.0, "paper_id": "p1", "journal": "J1", "corpus_snapshot_id": "snap1"},
        ]
        result = aggregate(rows)["claims"][0]
        self.assertEqual(result["snapshots"], ["snap1"])
        self.assertTrue(result["snapshot_known"])

    def test_ticket_rejection_excludes_claim(self) -> None:
        rows = [
            {"claim_id": "c1", "relation": "supports", "strength": 1.0, "paper_id": "p1", "journal": "J1"},
            {"claim_id": "c2", "relation": "supports", "strength": 1.0, "paper_id": "p2", "journal": "J2"},
        ]
        result = aggregate(rows, ticket_states={"c1": "rejected_rerun", "c2": "accepted_main"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["ticket_excluded_count"], 1)
        self.assertEqual(result["claims"][0]["claim_id"], "c2")
        self.assertEqual(result["claims"][0]["ticket_state"], "accepted_main")

    def test_excluded_claims_are_not_counted(self) -> None:
        rows = [
            {"claim_id": "c1", "relation": "supports", "strength": 1.0, "paper_id": "p1", "journal": "J1"},
            {"claim_id": "c2", "relation": "supports", "strength": 1.0, "paper_id": "p2", "journal": "J2"},
        ]
        result = aggregate(rows, {"c2"})
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["excluded_count"], 1)
        self.assertEqual(result["claims"][0]["claim_id"], "c1")

    def test_counts_and_mean(self) -> None:
        rows = [
            {"claim_id": "c1", "relation": "supports", "strength": 1.0, "paper_id": "p1", "journal": "J1"},
            {"claim_id": "c1", "relation": "refutes", "strength": 0.0, "paper_id": "p2", "journal": "J2"},
            {"claim_id": "c1", "relation": "supports", "strength": 0.5, "paper_id": "p1", "journal": "J1"},
        ]
        result = aggregate(rows)["claims"][0]
        self.assertEqual(result["support"], 2)
        self.assertEqual(result["oppose"], 1)
        self.assertEqual(result["papers"], 2)
        self.assertEqual(result["mean_strength"], 0.5)
        self.assertEqual(result["evidence_level"], "not_available")


if __name__ == "__main__":
    unittest.main()
