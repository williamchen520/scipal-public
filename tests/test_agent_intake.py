"""C1b tests: AgentResult -> ArbitrationIntake."""
from __future__ import annotations

import unittest

from services.agents.contracts import AgentManifest, AgentResult
from services.agents.intake import ArbitrationIntake
from services.arbitration.contracts import ArbitrationCase, ArbitrationDecision, ArbitrationPolicy, ArbitrationSubject

HASH = "b" * 64


def _manifest(intake="always"):
    return AgentManifest.from_dict(
        {
            "agent_id": "bio_runner",
            "version": "0.1.0",
            "kind": "analysis",
            "engine_ref": "local:bio",
            "execution_adapter": "local",
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
            "state_schema": {"type": "object"},
            "arbitration_policy": {"intake": intake, "subject_type": "run"},
        }
    )


def _result(status="completed", evidence=True, agent_id="bio_runner"):
    data = {
        "result_id": "res_1",
        "run_id": "run_1",
        "agent_id": agent_id,
        "agent_version": "0.1.0",
        "manifest_hash": HASH,
        "subject_ref": {"subject_type": "run", "subject_id": "run_1"},
        "status": status,
        "actual": {"mapping_rate": 0.91},
    }
    if evidence:
        data["evidence_refs"] = [
            {"source_kind": "computed", "document_id": "run_1", "anchor": {"run_id": "run_1"}}
        ]
    else:
        data["artifact_refs"] = [
            {"artifact_id": "art_1", "sha256": "c" * 64, "role": "output"}
        ]
    return AgentResult.from_dict(data)


class FakeService:
    def __init__(self, conflict=True):
        self.conflict = conflict
        self.opened = []

    def evaluate_subject(self, subject, positions):
        return ArbitrationDecision(
            case_id="case_1",
            state="pending" if self.conflict else "none",
            conflict=self.conflict,
        )

    def ensure_case(self, subject, positions, *, actor="system", reason=""):
        self.opened.append((subject, positions))
        return ArbitrationCase(
            case_id="case_1",
            subject=subject,
            policy=ArbitrationPolicy(),
            positions=tuple(positions),
            opened_by=actor,
        )


class AgentIntakeTest(unittest.TestCase):
    def test_always_accepts(self):
        outcome = ArbitrationIntake(FakeService()).submit(_result(), _manifest("always"))
        self.assertTrue(outcome.accepted)
        self.assertEqual(outcome.case_id, "case_1")

    def test_on_conflict_rejects_without_conflict(self):
        outcome = ArbitrationIntake(FakeService(False)).submit(_result(), _manifest("on_conflict"))
        self.assertFalse(outcome.accepted)
        self.assertIn("no conflict", outcome.reason)

    def test_failed_result_rejected(self):
        outcome = ArbitrationIntake(FakeService()).submit(_result(status="failed"), _manifest())
        self.assertFalse(outcome.accepted)

    def test_no_evidence_rejected(self):
        outcome = ArbitrationIntake(FakeService()).submit(_result(evidence=False), _manifest())
        self.assertFalse(outcome.accepted)

    def test_agent_mismatch_rejected(self):
        outcome = ArbitrationIntake(FakeService()).submit(_result(agent_id="other"), _manifest())
        self.assertFalse(outcome.accepted)
        self.assertIn("mismatch", outcome.reason)


if __name__ == "__main__":
    unittest.main()
