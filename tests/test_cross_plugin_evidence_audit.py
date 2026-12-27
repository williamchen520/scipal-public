"""P0.10 cross-plugin evidence / audit correlation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.plugins import PluginRegistry, PluginRunner
from services.runtime.orchestrator import Orchestrator, PluginInvocation


class CrossPluginEvidenceAuditTest(unittest.TestCase):
    def test_a_to_b_calls_share_correlation_and_evidence_audit(self):
        events = []
        registry = PluginRegistry().load()
        with tempfile.TemporaryDirectory() as tmp:
            runner = PluginRunner(registry, run_log=Path(tmp) / "runs.jsonl")
            orchestrator = Orchestrator(registry, runner, audit_sink=events.append)
            result = orchestrator.run_dag(
                [
                    PluginInvocation(
                        "a", "echo", {"text": "a"},
                        evidence_refs=("ev_a",),
                    ),
                    PluginInvocation(
                        "b", "claim_verifier",
                        {
                            "claim": {"claim_id": "c1", "text": "drug improves"},
                            "evidence": [
                                {"evidence_id": "e1", "quote": "significantly improved"},
                            ],
                        },
                        depends_on=("a",),
                        plugin_id="claim-verifier-rule",
                        evidence_refs=("ev_b",),
                        human_gate="gate_1",
                    ),
                ],
                task_id="task_p10",
                correlation_id="corr_p10",
            )
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(events), 2)
        self.assertTrue(all(event.correlation_id == "corr_p10" for event in events))
        self.assertTrue(all(event.task_id == "task_p10" for event in events))
        by_plugin = {event.plugin_id: event for event in events}
        self.assertEqual(by_plugin["echo"].metadata["evidence_refs"], ["ev_a"])
        self.assertIn("ev_b", by_plugin["claim-verifier-rule"].metadata["evidence_refs"])
        self.assertEqual(
            by_plugin["claim-verifier-rule"].metadata["human_gate"], "gate_1"
        )
        self.assertEqual(len({event.run_id for event in events}), 2)
        by_node = {item.invocation_id: item for item in result["results"]}
        steps = by_node["b"].decision_trace["steps"]
        self.assertTrue(any(
            step["decision_type"] == "approval" and step["selected"] == "gate_1"
            for step in steps
        ))
        self.assertTrue(any(
            step["decision_type"] == "artifact"
            and "ev_b" in step["evidence_refs"]
            for step in steps
        ))

    def test_results_keep_correlation_and_audit_event_ids(self):
        events = []
        registry = PluginRegistry().load()
        with tempfile.TemporaryDirectory() as tmp:
            runner = PluginRunner(registry, run_log=Path(tmp) / "runs.jsonl")
            orchestrator = Orchestrator(registry, runner, audit_sink=events.append)
            result = orchestrator.run_dag(
                [PluginInvocation("a", "echo", {"text": "a"})],
                task_id="task_p10", correlation_id="corr_p10",
            )
        item = result["results"][0]
        self.assertEqual(item.correlation_id, "corr_p10")
        self.assertEqual(item.audit_event_id, events[0].event_id)
        self.assertEqual(item.decision_trace["trace_version"], "decision-trace/v1")


if __name__ == "__main__":
    unittest.main()
