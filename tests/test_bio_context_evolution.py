"""BioContextPack Stage III offline evolution tests."""
from __future__ import annotations

import unittest

from services.runtime.bio_context import build_context_pack
from services.runtime.bio_context_evolution import cluster_episodes, replay_context_policy


class BioContextEvolutionTests(unittest.TestCase):
    def test_clusters_successful_episodes_into_candidate_playbook(self):
        episodes = [
            {"episode_id": "ep_1", "tool_id": "scanpy.qc", "tool_version": "1.0.0",
             "code_digest": "sha256:a", "outcome": "reviewed"},
            {"episode_id": "ep_2", "tool_id": "scanpy.qc", "tool_version": "1.0.0",
             "code_digest": "sha256:a", "outcome": "accepted"},
            {"episode_id": "ep_3", "tool_id": "scanpy.qc", "tool_version": "1.0.0",
             "code_digest": "sha256:a", "outcome": "rejected"},
        ]
        playbooks = cluster_episodes(episodes, min_successes=2)
        self.assertEqual(len(playbooks), 1)
        playbook = playbooks[0]
        self.assertEqual(playbook["status"], "candidate")
        self.assertTrue(playbook["requires_human_approval"])
        self.assertEqual(playbook["success_count"], 2)
        self.assertEqual(playbook["failure_count"], 1)
        self.assertEqual(playbook["source_episodes"], ["ep_1", "ep_2"])

    def test_replay_metrics_report_validity_and_coverage(self):
        good = build_context_pack(
            workspace_id="ws_1", case_id="case_1", stage="plan",
            policy_version="v1", data_class="public", token_budget=1000,
            nodes=[{"node_id": "case", "layer": "semantic",
                    "type": "case_context", "label": "case"}],
        )
        bad = build_context_pack(
            workspace_id="ws_1", case_id="case_2", stage="plan",
            policy_version="v1", data_class="public", token_budget=1000,
            nodes=[{"node_id": "other", "layer": "semantic",
                    "type": "unrelated", "label": "other"}],
        )
        report = replay_context_policy(
            [good, bad], stage="plan", budgets=(1000,),
            expected_types=("case_context",),
        )
        self.assertEqual(report["status"], "candidate")
        self.assertTrue(report["requires_human_approval"])
        row = report["results"][0]
        self.assertEqual(row["cases"], 2)
        self.assertEqual(row["valid"], 1)
        self.assertEqual(row["valid_rate"], 0.5)
        self.assertGreaterEqual(row["expected_type_coverage"], 0.0)


if __name__ == "__main__":
    unittest.main()
