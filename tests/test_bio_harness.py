"""Harness baselines: core contracts and bio-specific assertions."""
from __future__ import annotations

import unittest

from services.harness.adapters import LocalAdapter
from services.harness.baselines import (
    BASELINE_VERSION,
    BIO_ACTUALS,
    BIO_TRIALS,
    CORE_ACTUALS,
    CORE_TRIALS,
    all_trials,
)
from services.harness.contracts import TrialRun, TrialSpec
from services.harness.evaluator import evaluate
from services.harness.runner import TrialRunner


class MemoryStore:
    def __init__(self, trials):
        self.trials = {trial.trial_id: trial for trial in trials}
        self.runs = {}
        self.trace = []
        self.snapshots = {}

    def create_run(self, trial_id, *, snapshot_id="", idempotency_key=""):
        run_id = f"run_{len(self.runs) + 1}"
        run = TrialRun(run_id, trial_id, "queued", snapshot_id, idempotency_key)
        self.runs[run_id] = run
        return run

    def claim_queued(self, run_id=""):
        for key, run in self.runs.items():
            if run.status == "queued" and (not run_id or key == run_id):
                self.runs[key] = TrialRun(run.run_id, run.trial_id, "running", run.snapshot_id, run.idempotency_key)
                return self.runs[key]
        return None

    def get_trial(self, trial_id):
        return self.trials.get(trial_id)

    def get_snapshot(self, snapshot_id):
        return self.snapshots.get(snapshot_id)

    def finish_run(self, run_id, *, status, result=None, error="", assertions=()):
        run = self.runs[run_id]
        self.runs[run_id] = TrialRun(
            run.run_id,
            run.trial_id,
            status,
            run.snapshot_id,
            run.idempotency_key,
            result or {},
            error,
            tuple(assertions),
        )
        return self.runs[run_id]

    def add_trace(self, run_id, event):
        self.trace.append((run_id, event))


class BaselineTest(unittest.TestCase):
    def test_core_baselines_pass(self):
        for trial in CORE_TRIALS:
            assertions = evaluate(trial.assertions, CORE_ACTUALS[trial.trial_id])
            self.assertTrue(all(item.passed for item in assertions), trial.trial_id)

    def test_bio_baselines_pass(self):
        for trial in BIO_TRIALS:
            assertions = evaluate(trial.assertions, BIO_ACTUALS[trial.trial_id])
            self.assertTrue(all(item.passed for item in assertions), trial.trial_id)

    def test_baseline_set_is_versioned_and_complete(self):
        self.assertTrue(BASELINE_VERSION)
        self.assertEqual(len(all_trials()), 5)
        self.assertEqual(len(CORE_TRIALS), 3)
        self.assertEqual(len(BIO_TRIALS), 2)

    def test_bio_failure_does_not_block_core_run(self):
        core = CORE_TRIALS[0]
        bio = BIO_TRIALS[1]
        store = MemoryStore([core, bio])
        core_run = store.create_run(core.trial_id)
        bio_run = store.create_run(bio.trial_id)
        adapter = LocalAdapter(
            {
                core.agent_ref: lambda _trial, _snapshot: CORE_ACTUALS[core.trial_id],
                bio.agent_ref: lambda _trial, _snapshot: {"code": "wrong", "retryable": False},
            }
        )
        runner = TrialRunner(store, adapter)
        self.assertEqual(runner.run_once(bio_run.run_id).status, "failed")
        self.assertEqual(runner.run_once(core_run.run_id).status, "completed")


if __name__ == "__main__":
    unittest.main()
