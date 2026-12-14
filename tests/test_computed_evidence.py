"""P0-3: computed evidence and formal gate."""

from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from services.claims.service import formal_gate
from services.evidence.ref import EvidenceRef


class _Cursor:
    def fetchall(self):
        return []


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, *args, **kwargs):
        return _Cursor()


class ComputedEvidenceTest(unittest.TestCase):
    def test_computed_ref_round_trip(self) -> None:
        tree = {
            "source_kind": "computed",
            "document_id": "artifact_1",
            "node_id": "mapping_rate",
            "anchor": {
                "run_id": "run_1",
                "artifact_id": "artifact_1",
                "metric": "mapping_rate",
                "value": 0.91,
            },
            "quote": "mapping_rate=0.91",
        }
        ref = EvidenceRef.from_tree(tree)
        self.assertEqual(ref.source_kind, "computed")
        self.assertEqual(ref.document_id, "artifact_1")
        self.assertEqual(ref.anchor["run_id"], "run_1")
        self.assertEqual(ref.to_tree()["source_kind"], "computed")

    def test_computed_anchor_requires_run_and_artifact(self) -> None:
        with self.assertRaises(ValueError):
            EvidenceRef.from_tree({
                "source_kind": "computed",
                "document_id": "artifact_1",
                "anchor": {"metric": "x", "value": 1},
            })

    def test_claim_row_maps_computed_json(self) -> None:
        ref = EvidenceRef.from_claim_row({
            "source_type": "computed",
            "paper_id": None,
            "node_id": "mapping_rate",
            "computed_json": {"run_id": "r1", "artifact_id": "a1", "metric": "mapping_rate", "value": 0.9},
        })
        self.assertEqual(ref.source_kind, "computed")
        self.assertEqual(ref.document_id, "a1")
        self.assertEqual(ref.anchor["run_id"], "r1")

    def test_formal_gate_accepts_literature_plus_computed(self) -> None:
        card = {
            "claim_id": "c1",
            "claim_text": "A claim",
            "scope": "formal",
            "evidence": [
                {
                    "paper_id": "p1", "source_type": "literature", "node_type": "sentence",
                    "node_id": "s1", "corpus_snapshot_id": "snap",
                },
                {
                    "paper_id": None, "source_type": "computed", "node_type": "metric",
                    "node_id": "mapping_rate", "computed_json": {
                        "run_id": "r1", "artifact_id": "a1", "metric": "mapping_rate", "value": 0.9,
                    },
                },
            ],
        }
        decision = SimpleNamespace(state="none", conflict=False)
        with mock.patch("services.claims.pg_read.get_claim", return_value=card), \
             mock.patch("services.arbitration.service.ArbitrationService.evaluate_claim", return_value=decision), \
             mock.patch("services.db.pg_pool.core_connection", return_value=_Conn()):
            result = formal_gate("c1")
        self.assertTrue(result["checks"]["evidence_snapshot"])
        self.assertTrue(result["checks"]["anchors"])
        self.assertTrue(result["checks"]["independent_sources"])
        self.assertTrue(result["ok"])

    def test_migration_drops_paper_not_null(self) -> None:
        text = Path("deploy/sql/107_computed_evidence.sql").read_text(encoding="utf-8")
        self.assertIn("DROP NOT NULL", text)
        self.assertIn("computed_json", text)


if __name__ == "__main__":
    unittest.main()
