"""Contract tests for independent arbitration (Phase A)."""
from __future__ import annotations

import unittest
from pathlib import Path

from services.arbitration import (
    ArbitrationCase,
    ArbitrationPolicy,
    ArbitrationSubject,
    EvidencePosition,
    InMemoryArbitrationEngine,
)
from services.evidence.ref import EvidenceRef

ROOT = Path(__file__).resolve().parent.parent


def _lit(paper: str = "PMC1", node: str = "s1") -> EvidenceRef:
    return EvidenceRef(
        source_kind="literature",
        document_id=paper,
        node_id=node,
        quote="quote",
        anchor={"char_start": 0, "char_end": 5},
    )


def _computed(metric: str = "mapping_rate") -> EvidenceRef:
    return EvidenceRef(
        source_kind="computed",
        document_id="run_1",
        anchor={"run_id": "run_1", "metric": metric, "value": 0.41},
    )


def _case(*positions: EvidencePosition) -> ArbitrationCase:
    return ArbitrationCase(
        case_id="",
        subject=ArbitrationSubject(subject_type="claim", subject_id="claim_1"),
        policy=ArbitrationPolicy(),
        positions=positions,
    )


class ArbitrationContractTest(unittest.TestCase):
    def test_conflict_opens_pending_human_case(self):
        engine = InMemoryArbitrationEngine()
        case = engine.open(
            _case(
                EvidencePosition("p1", "literature_rag", "supports", (_lit(),)),
                EvidencePosition("p2", "bio_runner", "opposes", (_computed(),)),
            )
        )
        decision = engine.evaluate(case)
        self.assertTrue(decision.conflict)
        self.assertEqual(decision.state, "pending")
        self.assertTrue(decision.human_required)
        self.assertEqual(decision.independent_agents, 2)

    def test_computed_only_needs_no_paper(self):
        engine = InMemoryArbitrationEngine()
        case = engine.open(
            _case(EvidencePosition("p1", "bio_runner", "supports", (_computed(),)))
        )
        decision = engine.evaluate(case)
        self.assertFalse(decision.conflict)
        self.assertEqual(decision.state, "none")
        self.assertEqual(decision.independent_agents, 1)

    def test_mixed_evidence_is_one_position_set(self):
        engine = InMemoryArbitrationEngine()
        case = engine.open(
            _case(
                EvidencePosition("p1", "literature_rag", "supports", (_lit(),)),
                EvidencePosition("p2", "bio_runner", "supports", (_computed(),)),
            )
        )
        decision = engine.evaluate(case)
        self.assertFalse(decision.conflict)
        self.assertEqual(decision.independent_agents, 2)

    def test_transition_is_human_action(self):
        engine = InMemoryArbitrationEngine()
        case = engine.open(_case(EvidencePosition("p1", "bio_runner", "supports", (_computed(),))))
        reviewing = engine.transition(case.case_id, "reviewing", actor="human")
        self.assertEqual(reviewing.state, "reviewing")
        accepted = engine.transition(case.case_id, "accept_main", actor="human", reason="ok")
        self.assertEqual(accepted.state, "accepted_main")

    def test_core_does_not_import_agent_packages(self):
        for path in (ROOT / "services" / "arbitration").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("services.claims", text)
            self.assertNotIn("services.review", text)
            self.assertNotIn("services.watch", text)


if __name__ == "__main__":
    unittest.main()
