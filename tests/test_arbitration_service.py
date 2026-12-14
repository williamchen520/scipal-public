"""Service-level tests for claims -> arbitration mapping (Phase C)."""
from __future__ import annotations

import unittest
from contextlib import nullcontext

from services.arbitration.contracts import ArbitrationCase, EvidencePosition
from services.arbitration.service import ArbitrationService, positions_for_claim


class FakeStore:
    def __init__(self):
        self.cases = {}
        self.states = {}
        self.positions = {}
        self.events = []

    def transaction(self):
        return nullcontext(self)

    def commit(self):
        return None

    def list_cases(self, subject_type="", subject_id=""):
        values = list(self.cases.values())
        if subject_type:
            values = [c for c in values if c.subject.subject_type == subject_type]
        if subject_id:
            values = [c for c in values if c.subject.subject_id == subject_id]
        return values

    def create_case(self, case: ArbitrationCase, *, conn=None):
        self.cases[case.case_id] = case
        self.states[case.case_id] = "pending"
        return case

    def add_position(self, case_id, position, *, conn=None):
        self.positions.setdefault(case_id, []).append(position)

    def append_event(self, case_id, action, *, conn=None, **kwargs):
        self.events.append((case_id, action, kwargs))

    def update_state(self, case_id, state, *, conn=None):
        self.states[case_id] = state

    def state(self, case_id, *, conn=None):
        return self.states.get(case_id)

    def get_case(self, case_id, *, conn=None):
        return self.cases.get(case_id)


def _case_positions():
    return (
        EvidencePosition("p1", "literature_rag", "supports"),
        EvidencePosition("p2", "bio_runner", "opposes"),
    )


class ArbitrationServiceTest(unittest.TestCase):
    def test_open_then_transition(self):
        service = ArbitrationService(FakeStore())
        case = service.ensure_claim_case("c1", _case_positions())
        self.assertEqual(service.state("c1"), "pending")
        decision = service.transition_claim("c1", "reviewing", actor="human")
        self.assertEqual(decision.state, "reviewing")
        decision = service.transition_claim("c1", "accept_main", actor="human")
        self.assertEqual(decision.state, "accepted_main")

    def test_evaluate_without_case_does_not_write(self):
        store = FakeStore()
        service = ArbitrationService(store)
        decision = service.evaluate_claim("c1", _case_positions())
        self.assertTrue(decision.conflict)
        self.assertEqual(decision.state, "pending")
        self.assertEqual(store.cases, {})

    def test_transition_generic_case(self):
        store = FakeStore()
        service = ArbitrationService(store)
        case = service.ensure_claim_case("c2", _case_positions())
        decision = service.transition_case(case.case_id, "reviewing", actor="human")
        self.assertEqual(decision.state, "reviewing")
        self.assertEqual(service.get_case(case.case_id).case_id, case.case_id)

    def test_positions_map_agent_kind(self):
        positions = positions_for_claim(
            {
                "claim_id": "c1",
                "evidence": [
                    {"evidence_id": "e1", "paper_id": "PMC1", "relation": "supports"},
                    {"evidence_id": "e2", "paper_id": "run_1", "source_type": "computed", "relation": "opposes"},
                ],
            }
        )
        self.assertEqual(positions[0].agent_id, "literature_rag")
        self.assertEqual(positions[1].agent_id, "bio_runner")


if __name__ == "__main__":
    unittest.main()
