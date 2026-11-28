"""C2 tests: agent registry and fake agent -> arbitration intake."""
from __future__ import annotations

import unittest

from services.agents.contracts import AgentManifest, AgentResult
from services.agents.intake import ArbitrationIntake
from services.agents.registry import AgentRegistry
from services.arbitration.contracts import ArbitrationCase, ArbitrationDecision, ArbitrationPolicy

HASH = "e" * 64


def _manifest(agent_id="fake_agent"):
    return AgentManifest.from_dict(
        {
            "agent_id": agent_id,
            "version": "0.1.0",
            "kind": "analysis",
            "engine_ref": "local:fake",
            "execution_adapter": "local",
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
            "state_schema": {"type": "object"},
            "arbitration_policy": {"intake": "always", "subject_type": "run"},
        }
    )


class FakeAgent:
    def __init__(self, manifest):
        self.manifest = manifest

    def execute(self, task):
        return AgentResult.from_dict(
            {
                "result_id": "res_fake",
                "run_id": task["run_id"],
                "agent_id": self.manifest.agent_id,
                "agent_version": self.manifest.version,
                "manifest_hash": HASH,
                "subject_ref": {"subject_type": "run", "subject_id": task["run_id"]},
                "status": "completed",
                "actual": {"mapping_rate": 0.91},
                "evidence_refs": [
                    {"source_kind": "computed", "document_id": task["run_id"], "anchor": {"run_id": task["run_id"]}}
                ],
            }
        )


class FakeService:
    def evaluate_subject(self, subject, positions):
        return ArbitrationDecision(case_id="case_1", state="pending", conflict=True)

    def ensure_case(self, subject, positions, *, actor="system", reason=""):
        return ArbitrationCase("case_1", subject, ArbitrationPolicy(), tuple(positions), actor)


class AgentRegistryTest(unittest.TestCase):
    def test_register_and_execute_to_intake(self):
        manifest = _manifest()
        registry = AgentRegistry()
        registry.register(FakeAgent(manifest))
        agent = registry.get("fake_agent")
        self.assertIsNotNone(agent)
        result = agent.execute({"run_id": "run_1"})
        outcome = ArbitrationIntake(FakeService()).submit(result, manifest)
        self.assertTrue(outcome.accepted)
        self.assertEqual(outcome.case_id, "case_1")

    def test_duplicate_agent(self):
        registry = AgentRegistry()
        registry.register(FakeAgent(_manifest()))
        with self.assertRaises(ValueError):
            registry.register(FakeAgent(_manifest()))


if __name__ == "__main__":
    unittest.main()
