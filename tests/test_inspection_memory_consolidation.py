"""M3.1/M3.2 offline consolidation and replay metrics."""

from __future__ import annotations

import unittest
from unittest import mock

from services.runtime.inspection_memory_consolidation import (
    distill_candidate_skills,
    replay_metrics,
)
from services.runtime.tool_inspection_memory import ToolInspectionMemoryStore


def _episode(episode_id, cause="doc_conflict", tool_id="scanpy", status="rejected"):
    return {
        "episode_id": episode_id,
        "tool_id": tool_id,
        "tool_version": "1.0.0",
        "status": status,
        "failure_cause": cause,
        "feedback_evidence_refs": [{"source_kind": "tool_doc", "ref": "docs/qc"}],
    }


class ConsolidationTest(unittest.TestCase):
    def test_distills_candidates_with_sources_and_evidence(self):
        candidates = distill_candidate_skills(
            [_episode("e1"), _episode("e2"), _episode("e3", cause="evidence_missing")],
            min_support=2,
        )
        self.assertEqual(len(candidates), 1)
        candidate = candidates[0]
        self.assertEqual(candidate["status"], "candidate")
        self.assertEqual(candidate["skill_kind"], "failure_cause_check")
        self.assertEqual(candidate["source_episode_ids"], ["e1", "e2"])
        self.assertEqual(candidate["rule"]["failure_cause"], "doc_conflict")
        self.assertEqual(candidate["evidence_refs"], [{"source_kind": "tool_doc", "ref": "docs/qc"}])

    def test_store_consolidation_is_idempotent_for_existing_candidate(self):
        store = ToolInspectionMemoryStore()
        episodes = [_episode("e1"), _episode("e2")]
        with mock.patch.object(store, "list_episodes", return_value=episodes), \
             mock.patch.object(store, "list_skills", return_value=[]), \
             mock.patch.object(store, "propose_skill", side_effect=lambda *a, **k: {"status": "candidate"}) as propose:
            first = store.consolidate_candidates("ws_1", "u1", tool_id="scanpy")
            self.assertEqual(len(first), 1)
            self.assertEqual(propose.call_count, 1)
        candidate = distill_candidate_skills(episodes)[0]
        existing = [{
            "skill_id": candidate["skill_id"],
            "rule": candidate["rule"],
            "status": "candidate",
        }]
        with mock.patch.object(store, "list_episodes", return_value=episodes), \
             mock.patch.object(store, "list_skills", return_value=existing), \
             mock.patch.object(store, "propose_skill") as propose2:
            second = store.consolidate_candidates("ws_1", "u1", tool_id="scanpy")
        self.assertEqual(second, [])
        propose2.assert_not_called()

    def test_only_rejected_episodes_become_candidates(self):
        episodes = [
            _episode("e1", status="rejected"),
            _episode("e2", status="reviewed"),
            _episode("e3", status="stale"),
            _episode("e4", status="draft_pending_review"),
        ]
        candidates = distill_candidate_skills(episodes, min_support=1)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["source_episode_ids"], ["e1"])


class ReplayMetricsTest(unittest.TestCase):
    def test_domain_metrics_are_recomputable(self):
        metrics = replay_metrics([
            {
                "expected_critical_parameters": ["resolution", "min_genes"],
                "predicted_critical_parameters": ["resolution"],
                "expected_gate": False, "predicted_gate": True,
                "human_decision": "accepted", "regression_stable": True,
            },
            {
                "expected_critical_parameters": ["resolution"],
                "predicted_critical_parameters": ["resolution", "seed"],
                "expected_gate": True, "predicted_gate": True,
                "human_decision": "rejected", "regression_stable": False,
            },
        ])
        self.assertEqual(metrics["record_count"], 2)
        self.assertEqual(metrics["critical_parameter_recall"], 0.6667)
        self.assertEqual(metrics["critical_parameter_precision"], 0.6667)
        self.assertEqual(metrics["gate_false_positive_rate"], 0.5)
        self.assertEqual(metrics["human_acceptance_rate"], 0.5)
        self.assertEqual(metrics["regression_stability"], 0.5)

    def test_empty_metrics_are_none(self):
        metrics = replay_metrics([])
        self.assertEqual(metrics["record_count"], 0)
        self.assertIsNone(metrics["critical_parameter_recall"])


if __name__ == "__main__":
    unittest.main()
