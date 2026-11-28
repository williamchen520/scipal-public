"""C1a tests: AgentManifest and AgentResult contracts."""
from __future__ import annotations

import unittest

from services.agents.contracts import (
    AgentContractError,
    AgentManifest,
    AgentResult,
)

HASH = "a" * 64


def manifest_dict(**overrides):
    data = {
        "agent_id": "bio_runner",
        "version": "0.1.0",
        "kind": "analysis",
        "engine_ref": "nextflow:scrnaseq@1.0",
        "execution_adapter": "nextflow",
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
        "state_schema": {"type": "object"},
        "arbitration_policy": {"intake": "on_conflict", "subject_type": "run"},
        "adjustable_parameters": [
            {"name": "clustering.resolution", "type": "number", "target_step": "clustering", "min": 0.2, "max": 2.0}
        ],
        "permissions": {"data_class": "raw", "network": False, "cloud": False},
    }
    data.update(overrides)
    return data


def result_dict(**overrides):
    data = {
        "result_id": "res_1",
        "run_id": "run_1",
        "agent_id": "bio_runner",
        "agent_version": "0.1.0",
        "manifest_hash": HASH,
        "subject_ref": {"subject_type": "run", "subject_id": "run_1"},
        "status": "completed",
        "actual": {"mapping_rate": 0.91},
        "evidence_refs": [
            {
                "source_kind": "computed",
                "document_id": "run_1",
                "anchor": {"run_id": "run_1", "metric": "mapping_rate"},
            }
        ],
    }
    data.update(overrides)
    return data


class AgentManifestTest(unittest.TestCase):
    def test_valid_manifest(self):
        manifest = AgentManifest.from_dict(manifest_dict())
        self.assertEqual(manifest.agent_id, "bio_runner")
        self.assertEqual(manifest.adjustable_parameters[0].max, 2.0)

    def test_invalid_agent_id(self):
        with self.assertRaises(AgentContractError):
            AgentManifest.from_dict(manifest_dict(agent_id="Bio Runner"))

    def test_invalid_adapter(self):
        with self.assertRaises(AgentContractError):
            AgentManifest.from_dict(manifest_dict(execution_adapter="magic"))

    def test_invalid_parameter_bounds(self):
        with self.assertRaises(AgentContractError):
            AgentManifest.from_dict(
                manifest_dict(
                    adjustable_parameters=[
                        {"name": "x", "type": "number", "target_step": "s", "min": 2, "max": 1}
                    ]
                )
            )


class AgentResultTest(unittest.TestCase):
    def test_valid_computed_result(self):
        result = AgentResult.from_dict(result_dict())
        self.assertEqual(result.evidence_refs[0].source_kind, "computed")
        self.assertEqual(result.subject_ref.subject_type, "run")

    def test_completed_requires_evidence_or_artifact(self):
        with self.assertRaises(AgentContractError):
            AgentResult.from_dict(result_dict(evidence_refs=[]))

    def test_failed_may_have_no_evidence(self):
        result = AgentResult.from_dict(result_dict(status="failed", evidence_refs=[]))
        self.assertEqual(result.status, "failed")

    def test_invalid_subject_type(self):
        with self.assertRaises(AgentContractError):
            AgentResult.from_dict(result_dict(subject_ref={"subject_type": "paper", "subject_id": "x"}))


if __name__ == "__main__":
    unittest.main()
