"""B8b: computed evidence bridge tests."""

from __future__ import annotations

import unittest
from unittest import mock

from services.evidence.ref import EvidenceRef
from services.runtime.bio_evidence import (
    BioEvidenceError,
    attach_computed_from_run,
    build_computed_from_run,
)
from flask import Flask
from routes.bio import build_bio_blueprint


def run_row(**overrides):
    data = {
        "run_id": "run_1",
        "metrics_json": '{"mapping_rate": 0.91}',
        "artifact_refs": [{"artifact_id": "artifact_qc", "sha256": "sha256:abc", "role": "output"}],
        "tool_id": "scanpy-pbmc3k", "tool_version": "0.1.0", "site_id": "site_lab",
        "code_digest": "sha256:code", "plan_hash": "sha256:plan", "validation_id": "val_1",
        "validation_tier": "L3", "sampling_manifest_id": "sm_1",
        "planned_json": '{"tool_contract": {"contract_id": "tc_1", "contract_hash": "sha256:contract"}}',
    }
    data.update(overrides)
    return data


class BioEvidenceTest(unittest.TestCase):
    def test_build_computed_from_run(self):
        computed = build_computed_from_run(run_row(), {"metric": "mapping_rate", "threshold": 0.7,
            "literature_refs": [{"paper_id": "pm1", "sentence_id": "s1"}]})
        self.assertEqual(computed["run_id"], "run_1")
        self.assertEqual(computed["artifact_id"], "artifact_qc")
        self.assertEqual(computed["value"], 0.91)
        self.assertEqual(computed["threshold"], 0.7)
        self.assertEqual(computed["tool_id"], "scanpy-pbmc3k")
        self.assertEqual(computed["contract_id"], "tc_1")
        self.assertEqual(computed["contract_hash"], "sha256:contract")
        self.assertEqual(computed["validation_id"], "val_1")
        self.assertEqual(computed["sampling_manifest_id"], "sm_1")
        self.assertEqual(computed["artifact_sha256"], "sha256:abc")
        self.assertEqual(computed["literature_refs"][0]["paper_id"], "pm1")
        tree = {"source_kind": "computed", "document_id": "artifact_qc", "node_id": "mapping_rate",
                "anchor": {"run_id": "run_1", "artifact_id": "artifact_qc", "metric": "mapping_rate", "value": 0.91}}
        self.assertEqual(EvidenceRef.from_tree(tree).source_kind, "computed")

    def test_missing_metric(self):
        with self.assertRaises(BioEvidenceError) as ctx:
            build_computed_from_run(run_row(), {"metric": "missing"})
        self.assertEqual(ctx.exception.code, "metric_not_found")

    def test_attach_uses_existing_claim_write_path(self):
        with mock.patch("services.runtime.bio_evidence.pg_write.add_computed_evidence", return_value={"claim_id": "c1"}) as write:
            result = attach_computed_from_run("c1", run_row(), {"metric": "mapping_rate"}, actor="u1")
        self.assertEqual(result["claim_id"], "c1")
        args = write.call_args.args
        self.assertEqual(args[0], "c1")
        self.assertEqual(args[1]["run_id"], "run_1")
        self.assertEqual(write.call_args.kwargs["actor"], "u1")

    def test_attach_literature_refs_as_separate_evidence(self):
        with mock.patch("services.runtime.bio_evidence.pg_write.add_computed_evidence", return_value={"claim_id": "c1"}), \
             mock.patch("services.runtime.bio_evidence.pg_write.add_evidence", return_value={"claim_id": "c1"}) as add:
            attach_computed_from_run("c1", run_row(), {
                "metric": "mapping_rate", "literature_refs": [{"paper_id": "pm1", "sentence_id": "s1"}],
            }, actor="u1")
        self.assertEqual(add.call_args.args[1], "s1")
        self.assertEqual(add.call_args.args[2], "supports")


class BioEvidenceRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_route(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.get_bio_run", return_value=run_row()), \
             mock.patch("routes.bio.attach_computed_from_run", return_value={"claim_id": "c1"}):
            response = self.client.post("/api/bio/runs/run_1/computed-evidence", json={"claim_id": "c1", "metric": "mapping_rate"})
        self.assertEqual(response.status_code, 201)

    def test_claim_required(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"):
            response = self.client.post("/api/bio/runs/run_1/computed-evidence", json={"metric": "mapping_rate"})
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
