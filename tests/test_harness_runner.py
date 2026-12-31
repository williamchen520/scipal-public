"""H3 runner and local adapter tests."""
from __future__ import annotations

import os
import unittest
from unittest import mock

from services.harness.adapters import LocalAdapter
from services.harness.contracts import TrialRun, TrialSpec
from services.harness.runner import TrialRunner


class FakeStore:
    def __init__(self, trial):
        self.trials = {trial.trial_id: trial}
        self.snapshots = {}
        self.runs = {}
        self.trace = []

    def claim_queued(self, run_id=""):
        for key, run in self.runs.items():
            if run.status == "queued" and (not run_id or key == run_id):
                self.runs[key] = TrialRun(run.run_id, run.trial_id, "running", run.snapshot_id)
                return self.runs[key]
        return None

    def get_trial(self, trial_id):
        return self.trials.get(trial_id)

    def get_snapshot(self, snapshot_id):
        return self.snapshots.get(snapshot_id)

    def finish_run(self, run_id, *, status, result=None, error="", assertions=()):
        run = self.runs[run_id]
        self.runs[run_id] = TrialRun(run.run_id, run.trial_id, status, run.snapshot_id, run.idempotency_key, result or {}, error, tuple(assertions))
        return self.runs[run_id]

    def add_trace(self, run_id, event):
        self.trace.append((run_id, event))


class HarnessRunnerTest(unittest.TestCase):
    def test_local_adapter_completes(self):
        trial = TrialSpec(
            "t1",
            "mapping",
            agent_ref="local.mapping",
            assertions=({"name": "m", "kind": "range", "path": "mapping_rate", "min": 0.8},),
        )
        store = FakeStore(trial)
        store.runs["r1"] = TrialRun("r1", "t1", "queued")
        adapter = LocalAdapter({"local.mapping": lambda _trial, _snapshot: {"actual": {"mapping_rate": 0.91}}})
        result = TrialRunner(store, adapter).run_once("r1")
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.assertions[0].passed)

    def test_missing_handler_fails(self):
        trial = TrialSpec("t1", "x", agent_ref="missing")
        store = FakeStore(trial)
        store.runs["r1"] = TrialRun("r1", "t1", "queued")
        result = TrialRunner(store, LocalAdapter()).run_once("r1")
        self.assertEqual(result.status, "failed")
        self.assertIn("no local handler", result.error)

    def test_runner_records_latency_and_adapter_metrics(self):
        trial = TrialSpec(
            "t1",
            "mapping",
            agent_ref="local.mapping",
            assertions=({"name": "m", "kind": "range", "path": "mapping_rate", "min": 0.8},),
        )
        store = FakeStore(trial)
        store.runs["r1"] = TrialRun("r1", "t1", "queued")
        adapter = LocalAdapter({
            "local.mapping": lambda _trial, _snapshot: {
                "actual": {"mapping_rate": 0.91},
                "metrics": {"cost_usd": 0.01},
            }
        })
        result = TrialRunner(store, adapter).run_once("r1")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.result["metrics"], {"cost_usd": 0.01})
        self.assertIn("elapsed_ms", result.result)
        self.assertIsNone(result.result["latency_budget_ms"])
        self.assertTrue(any(event.kind == "timing" for _run_id, event in store.trace))

    def test_runner_marks_latency_budget_exceeded(self):
        trial = TrialSpec(
            "t1",
            "mapping",
            agent_ref="local.mapping",
            assertions=({"name": "m", "kind": "range", "path": "mapping_rate", "min": 0.8},),
        )
        store = FakeStore(trial)
        store.runs["r1"] = TrialRun("r1", "t1", "queued")
        adapter = LocalAdapter({"local.mapping": lambda _trial, _snapshot: {"mapping_rate": 0.91}})
        with mock.patch.dict(os.environ, {"SCIPAL_HARNESS_LATENCY_BUDGET_RUN_MS": "100"}), \
             mock.patch("services.harness.runner.time.perf_counter", side_effect=[0.0, 1.0]):
            result = TrialRunner(store, adapter).run_once("r1")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.result["elapsed_ms"], 1000.0)
        self.assertEqual(result.result["latency_budget_ms"], 100.0)
        self.assertTrue(result.result["budget_exceeded"])
        timing = next(event for _run_id, event in store.trace if event.kind == "timing")
        self.assertTrue(timing.payload["budget_exceeded"])


if __name__ == "__main__":
    unittest.main()
