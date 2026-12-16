"""M3.3 arbitration precedent lookup is read-only and advisory."""

from __future__ import annotations

import unittest

from services.arbitration.contracts import (
    ArbitrationCase,
    ArbitrationPolicy,
    ArbitrationSubject,
    EvidencePosition,
)
from services.arbitration.service import ArbitrationService
from services.arbitration.precedents import find_precedents


def _case(case_id, subject_id, rationale, policy_id="default", workspace_id="ws_a"):
    return ArbitrationCase(
        case_id=case_id,
        subject=ArbitrationSubject(
            subject_type="claim", subject_id=subject_id, workspace_id=workspace_id,
        ),
        policy=ArbitrationPolicy(policy_id=policy_id),
        positions=(EvidencePosition("p1", "literature_rag", "supports", rationale=rationale),),
    )


class PrecedentTest(unittest.TestCase):
    def test_only_resolved_other_subject_cases_are_returned(self):
        cases = [
            _case("c1", "claim_1", "tumor purity threshold"),
            _case("c2", "claim_1", "current subject"),
            _case("c3", "claim_2", "purity threshold filtering"),
            _case("c4", "claim_3", "unrelated topic"),
        ]
        states = {"c1": "accepted_main", "c2": "pending", "c3": "pending", "c4": "accepted_side"}
        results = find_precedents(
            cases, subject_type="claim", subject_id="claim_1",
            query="purity threshold", states=states, limit=5,
        )
        self.assertEqual([item["case_id"] for item in results], ["c4"])
        self.assertTrue(all(item["advisory"] for item in results))
        self.assertEqual(results[0]["score"], 0.0)

    def test_limit_validation(self):
        with self.assertRaises(ValueError):
            find_precedents([], subject_type="claim", subject_id="x", limit=0)

    def test_other_workspace_is_not_a_precedent(self):
        cases = [
            _case("c1", "claim_1", "purity threshold", workspace_id="ws_a"),
            _case("c2", "claim_2", "purity threshold", workspace_id="ws_b"),
        ]
        results = find_precedents(
            cases,
            subject_type="claim", subject_id="claim_1",
            query="purity", states={"c1": "accepted_main", "c2": "accepted_main"},
            workspace_id="ws_a",
        )
        self.assertEqual(results, [])

    def test_service_delegates_to_store(self):
        class FakeStore:
            def __init__(self):
                self.audit_calls = []

            def list_cases(self, subject_type="", subject_id="", *, workspace_id=""):
                return [_case("c1", "claim_1", "purity"), _case("c2", "claim_2", "purity")]

            def state(self, case_id):
                return {"c1": "accepted_main", "c2": "accepted_main"}[case_id]

            def append_precedent_audit(self, **kwargs):
                self.audit_calls.append(kwargs)

        service = ArbitrationService(store=FakeStore())
        results = service.find_precedents(
            "claim", "claim_1", query="purity", actor="human", workspace_id="ws_a",
        )
        self.assertEqual([item["case_id"] for item in results], ["c2"])
        self.assertEqual(service.store.audit_calls, [{
            "workspace_id": "ws_a",
            "subject_type": "claim",
            "subject_id": "claim_1",
            "query": "purity",
            "case_ids": ["c2"],
            "actor": "human",
        }])


if __name__ == "__main__":
    unittest.main()
