"""P0.9 deterministic plugin orchestrator tests."""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from services.plugins import PluginRegistry, PluginRunner
from services.runtime.orchestrator import (
    OrchestrationError,
    Orchestrator,
    PluginInvocation,
    topological_order,
)


class RuntimeOrchestratorTest(unittest.TestCase):
    def _orchestrator(self, root: Path, events=None):
        registry = PluginRegistry().load()
        runner = PluginRunner(registry, run_log=root / "runs.jsonl")
        return Orchestrator(registry, runner, audit_sink=events.append if events is not None else None)

    def test_capability_routing_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp))
            self.assertEqual(
                orchestrator.resolve(PluginInvocation("i1", "echo", {})).id,
                "echo",
            )
            self.assertEqual(
                orchestrator.resolve(PluginInvocation("i2", "retriever", {})).id,
                "retriever-bm25",
            )

    def test_dag_runs_in_topological_order_and_audits(self):
        events = []
        invocations = [
            PluginInvocation("a", "echo", {"text": "a"}),
            PluginInvocation("b", "echo", {"text": "b"}, depends_on=("a",)),
            PluginInvocation("c", "echo", {"text": "c"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp), events)
            result = orchestrator.run_dag(invocations)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["order"], [item.invocation_id for item in topological_order(invocations)])
        self.assertEqual(len(events), 3)
        self.assertTrue(all(item.plugin_id == "echo" for item in result["results"]))

    def test_failure_is_isolated_to_dependents(self):
        invocations = [
            PluginInvocation(
                "bad", "claim_verifier", {"claim": {"text": "x"}, "evidence": []},
                plugin_id="claim-verifier-rule",
            ),
            PluginInvocation("dependent", "echo", {"text": "x"}, depends_on=("bad",)),
            PluginInvocation("independent", "echo", {"text": "ok"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp))
            result = orchestrator.run_dag(invocations)
        by_id = {item.invocation_id: item for item in result["results"]}
        self.assertFalse(result["ok"])
        self.assertEqual(by_id["bad"].status, "failed")
        self.assertEqual(by_id["dependent"].status, "skipped")
        self.assertEqual(by_id["independent"].status, "succeeded")

    def test_timeout_is_reported_and_does_not_break_independent_node(self):
        invocations = [
            PluginInvocation("slow", "echo", {"text": "slow"}, timeout_seconds=0.01),
            PluginInvocation("fast", "echo", {"text": "fast"}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp))

            original_run = orchestrator.runner.run

            def slow_run(plugin_id, payload, **kwargs):
                if payload.get("text") == "slow":
                    time.sleep(0.2)
                    raise RuntimeError("late")
                return original_run(plugin_id, payload, **kwargs)

            with mock.patch.object(orchestrator.runner, "run", side_effect=slow_run):
                result = orchestrator.run_dag(invocations)
        by_id = {item.invocation_id: item for item in result["results"]}
        self.assertEqual(by_id["slow"].status, "timeout")
        self.assertEqual(by_id["fast"].status, "succeeded")

    def test_cycle_and_unknown_dependency_are_rejected(self):
        with self.assertRaises(OrchestrationError):
            topological_order([
                PluginInvocation("a", "echo", {}, depends_on=("b",)),
                PluginInvocation("b", "echo", {}, depends_on=("a",)),
            ])
        with self.assertRaises(OrchestrationError):
            topological_order([
                PluginInvocation("a", "echo", {}, depends_on=("missing",)),
            ])


if __name__ == "__main__":
    unittest.main()
