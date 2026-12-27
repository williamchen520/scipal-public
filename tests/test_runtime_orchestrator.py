"""P0.9 deterministic plugin orchestrator tests."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from services.plugins import PluginRegistry, PluginRunner
from services.runtime.decision_trace import validate_decision_trace
from services.runtime.orchestrator import (
    OrchestrationError,
    Orchestrator,
    PluginInvocation,
    RetryPolicy,
    dump_dag,
    load_dag,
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
        self.assertEqual(validate_decision_trace(by_id["bad"].decision_trace), [])
        self.assertEqual(validate_decision_trace(by_id["dependent"].decision_trace), [])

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
        self.assertEqual(validate_decision_trace(by_id["slow"].decision_trace), [])
        self.assertTrue(any(
            step["decision_type"] == "result" and step["selected"] == "timeout"
            for step in by_id["slow"].decision_trace["steps"]
        ))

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

    def test_retry_policy_retries_until_success_or_exhaustion(self):
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp))
            original = orchestrator.runner.run
            calls = []

            def flaky(plugin_id, payload, **kwargs):
                calls.append(payload.get("text"))
                if len(calls) < 3:
                    raise RuntimeError("transient")
                return original(plugin_id, payload, **kwargs)

            with mock.patch.object(orchestrator.runner, "run", side_effect=flaky):
                result = orchestrator.run_dag([
                    PluginInvocation(
                        "retry", "echo", {"text": "x"},
                        retry_policy=RetryPolicy(max_attempts=3, backoff_seconds=0),
                    ),
                ])
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["results"][0].attempts, 3)
            self.assertEqual(validate_decision_trace(result["results"][0].decision_trace), [])
            self.assertTrue(any(
                step["decision_type"] == "retry"
                for step in result["results"][0].decision_trace["steps"]
            ))

            with mock.patch.object(
                orchestrator.runner, "run", side_effect=RuntimeError("permanent"),
            ):
                failed = orchestrator.run_dag([
                    PluginInvocation(
                        "exhausted", "echo", {"text": "y"},
                        retry_policy=RetryPolicy(max_attempts=2, backoff_seconds=0),
                    ),
                ])
            self.assertFalse(failed["ok"])
            self.assertEqual(failed["results"][0].status, "failed")
            self.assertEqual(failed["results"][0].attempts, 2)
            self.assertEqual(validate_decision_trace(failed["results"][0].decision_trace), [])
            self.assertTrue(any(
                step["decision_type"] == "retry"
                for step in failed["results"][0].decision_trace["steps"]
            ))

    def test_cache_key_reuses_successful_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp))
            original = orchestrator.runner.run
            calls = []

            def counted(plugin_id, payload, **kwargs):
                calls.append(payload.get("text"))
                return original(plugin_id, payload, **kwargs)

            with mock.patch.object(orchestrator.runner, "run", side_effect=counted):
                result = orchestrator.run_dag([
                    PluginInvocation("a", "echo", {"text": "same"}, cache_key="k1"),
                    PluginInvocation("b", "echo", {"text": "same"}, cache_key="k1"),
                ])
        self.assertTrue(result["ok"])
        self.assertEqual(len(calls), 1)
        self.assertFalse(result["results"][0].cached)
        self.assertTrue(result["results"][1].cached)
        self.assertTrue(any(
            step["decision_type"] == "policy" and step["selected"] == "cache_hit"
            for step in result["results"][1].decision_trace["steps"]
        ))

    def test_idempotency_key_reuses_successful_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            orchestrator = self._orchestrator(Path(tmp))
            original = orchestrator.runner.run
            calls = []

            def counted(plugin_id, payload, **kwargs):
                calls.append(payload.get("text"))
                return original(plugin_id, payload, **kwargs)

            with mock.patch.object(orchestrator.runner, "run", side_effect=counted):
                result = orchestrator.run_dag([
                    PluginInvocation("a", "echo", {"text": "same"}, idempotency_key="i1"),
                    PluginInvocation("b", "echo", {"text": "same"}, idempotency_key="i1"),
                ])
        self.assertTrue(result["ok"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(result["results"][1].status, "succeeded")
        self.assertTrue(result["results"][1].cached)
        self.assertTrue(any(
            step["decision_type"] == "policy" and step["selected"] == "idempotency_hit"
            for step in result["results"][1].decision_trace["steps"]
        ))

    def test_dag_json_roundtrip_preserves_retry_and_dependency_fields(self):
        invocations = [
            PluginInvocation(
                "a", "echo", {"text": "a"},
                execution_backend="local",
                retry_policy=RetryPolicy(max_attempts=3, backoff_seconds=0.5),
                cache_key="cache-a",
                idempotency_key="idem-a",
            ),
            PluginInvocation("b", "echo", {"text": "b"}, depends_on=("a",)),
        ]
        loaded = load_dag(json.loads(json.dumps(dump_dag(invocations))))
        self.assertEqual(loaded[0].retry_policy.max_attempts, 3)
        self.assertEqual(loaded[0].execution_backend, "local")
        self.assertEqual(loaded[0].cache_key, "cache-a")
        self.assertEqual(loaded[0].idempotency_key, "idem-a")
        self.assertEqual(loaded[1].depends_on, ("a",))


if __name__ == "__main__":
    unittest.main()
