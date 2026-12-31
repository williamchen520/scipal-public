"""Bio run creation persists the workflow contract for the worker."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from services.experiments import bio_runs
from services.provenance.analysis_manifest import (
    build_analysis_manifest,
    verify_analysis_manifest,
)


def _contract() -> dict:
    return {
        "mode": "stepwise",
        "nodes": [
            {
                "node_id": "qc",
                "code_release_id": "test@1",
                "code_digest": "sha256:test",
                "entrypoint": "scripts/scanpy_pbmc3k_step.py",
                "params_schema": {},
                "gate_policy": "none",
                "checkpoint": True,
            }
        ],
        "edges": [],
    }


class BioRunWorkflowContractTest(unittest.TestCase):
    def test_planned_json_persists_workflow_contract(self):
        tool = {
            "workspace_id": "ws_1",
            "tool_id": "scanpy",
            "version": "1.0.0",
            "status": "active",
            "image_digest": "sha256:image",
            "engine_ref": "local:scanpy",
            "container_image": "",
            "resource_profile": {},
            "release_status": "approved",
        }
        first = mock.MagicMock()
        first.fetchone.return_value = None
        inserted = mock.MagicMock()
        stored = mock.MagicMock()
        stored.fetchone.return_value = {"run_id": "bio_1"}
        with mock.patch.object(bio_runs, "ToolRegistry") as registry, \
             mock.patch.object(bio_runs, "ToolContractRegistry") as contracts, \
             mock.patch.object(bio_runs, "parameter_memory_hints", return_value={}), \
             mock.patch("services.runtime.tool_inspection_memory.ToolInspectionMemoryStore") as skill_store, \
             mock.patch.object(bio_runs, "core_connection") as connection:
            registry.return_value.get.return_value = tool
            contracts.return_value.resolve_for_run.return_value = None
            skill_store.return_value.get_skill.return_value = {
                "skill_id": "skill_1", "version": 1, "tool_id": "scanpy",
                "tool_version": "1.0.0", "skill_kind": "failure_cause_check",
                "rule": {"a": 1}, "status": "approved",
            }
            pg = connection.return_value.__enter__.return_value
            pg.execute.side_effect = [first, inserted, stored]
            result = bio_runs.create_bio_run(
                "ws_1",
                "u_1",
                {
                    "tool_id": "scanpy",
                    "tool_version": "1.0.0",
                    "workflow_contract": _contract(),
                    "skill_refs": [{"skill_id": "skill_1", "version": 1}],
                },
            )
        self.assertEqual(result["run_id"], "bio_1")
        insert_sql, insert_params = pg.execute.call_args_list[1].args
        self.assertIn("INSERT INTO experiment_runs", insert_sql)
        planned = json.loads(next(
            item for item in insert_params
            if isinstance(item, str) and '"parameters"' in item
        ))
        self.assertEqual(planned["workflow_contract"], _contract())
        self.assertTrue(planned["workflow_contract_hash"].startswith("sha256:"))
        manifest = planned["analysis_manifest"]
        self.assertEqual(manifest["run_id"], planned["analysis_manifest"]["run_id"])
        self.assertEqual(manifest["tool_versions"][0]["tool_id"], "scanpy")
        self.assertEqual(manifest["digests"]["code"], "")
        self.assertTrue(verify_analysis_manifest(manifest))
        self.assertEqual(manifest["skills"][0]["skill_id"], "skill_1")

    def test_analysis_manifest_signature_detects_tampering(self):
        with mock.patch.dict(os.environ, {"SCIPAL_ANALYSIS_MANIFEST_KEY": "test-key"}, clear=False):
            manifest = build_analysis_manifest(
                workspace_id="ws_1",
                run_id="run_1",
                tool_id="scanpy",
                tool_version="1.0.0",
                parameters={"min_genes": 200},
                random_seed=7,
                code_digest="sha256:code",
                environment_digest="sha256:env",
                evidence_digest="sha256:evidence",
            )
            self.assertTrue(manifest["signature"].startswith("hmac-sha256:"))
            self.assertTrue(verify_analysis_manifest(manifest))
            manifest["parameters"]["min_genes"] = 999
        self.assertFalse(verify_analysis_manifest(manifest))


if __name__ == "__main__":
    unittest.main()
