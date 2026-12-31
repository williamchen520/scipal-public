"""Tests for Harness H1 core: evaluator, trial service, import boundary."""
from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from services.harness.contracts import AssertionResult, Snapshot, TrialRun, TrialSpec
from services.harness.evaluator import evaluate
from services.harness.service import TrialService
from services.harness.store import HarnessStore

ROOT = Path(__file__).resolve().parent.parent


class FakeStore:
    def __init__(self):
        self.trials = {}
        self.snapshots = {}
        self.runs = {}
        self.trace = []

    def create_trial(self, spec):
        self.trials[spec.trial_id] = spec
        return spec

    def get_trial(self, trial_id):
        return self.trials.get(trial_id)

    def create_snapshot(self, snapshot):
        self.snapshots[snapshot.snapshot_id] = snapshot
        return snapshot

    def create_run(self, trial_id, *, snapshot_id="", idempotency_key=""):
        run_id = f"run_{len(self.runs) + 1}"
        run = TrialRun(run_id, trial_id, "queued", snapshot_id, idempotency_key)
        self.runs[run_id] = run
        return run

    def get_run(self, run_id):
        return self.runs.get(run_id)

    def mark_running(self, run_id):
        run = self.runs[run_id]
        self.runs[run_id] = TrialRun(run.run_id, run.trial_id, "running", run.snapshot_id, run.idempotency_key)

    def finish_run(self, run_id, *, status, result=None, error="", assertions=()):
        run = self.runs[run_id]
        self.runs[run_id] = TrialRun(
            run.run_id, run.trial_id, status, run.snapshot_id, run.idempotency_key, result or {}, error, tuple(assertions)
        )
        return self.runs[run_id]

    def add_trace(self, run_id, event):
        self.trace.append((run_id, event))

    def list_trace(self, run_id, *, after_seq=0, limit=200):
        return [{"seq": event.seq, "kind": event.kind, "payload": event.payload} for rid, event in self.trace if rid == run_id]

    def cancel(self, run_id):
        run = self.runs[run_id]
        self.runs[run_id] = TrialRun(run.run_id, run.trial_id, "cancelled", run.snapshot_id, run.idempotency_key)
        return self.runs[run_id]


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _Connection:
    def __init__(self, rows):
        self.calls = []
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        rows = self.rows.pop(0) if self.rows else []
        return _Cursor(rows)


class HarnessCoreTest(unittest.TestCase):
    def test_exact_and_range(self):
        results = evaluate(
            (
                {"name": "mapping", "kind": "range", "path": "metrics.mapping_rate", "min": 0.8},
                {"name": "label", "kind": "exact", "path": "label", "expected": "ok"},
            ),
            {"metrics": {"mapping_rate": 0.91}, "label": "ok"},
        )
        self.assertTrue(all(item.passed for item in results))
        self.assertEqual(len(results), 2)

    def test_range_fails(self):
        result = evaluate(
            ({"name": "mapping", "kind": "range", "path": "mapping_rate", "min": 0.8},),
            {"mapping_rate": 0.41},
        )[0]
        self.assertFalse(result.passed)

    def test_trial_submit_execute(self):
        store = FakeStore()
        service = TrialService(store)
        service.create_trial(
            TrialSpec(
                trial_id="t1",
                name="mapping smoke",
                assertions=({"name": "mapping", "kind": "range", "path": "mapping_rate", "min": 0.8},),
            )
        )
        service.create_snapshot(Snapshot("s1", dataset_hash="abc", image_digest="sha256:x"))
        run = service.submit("t1", snapshot_id="s1", idempotency_key="idem-1")
        result = service.execute(run.run_id, {"mapping_rate": 0.91})
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.assertions[0].passed)
        self.assertTrue(service.trace(run.run_id))

    def test_replay_and_compare(self):
        store = FakeStore()
        service = TrialService(store)
        service.create_trial(
            TrialSpec(
                trial_id="t1",
                name="mapping smoke",
                assertions=({"name": "mapping", "kind": "range", "path": "mapping_rate", "min": 0.8},),
            )
        )
        first = service.submit("t1")
        first = service.execute(first.run_id, {"mapping_rate": 0.91})
        second = service.replay(first.run_id, {"mapping_rate": 0.41})
        self.assertEqual(second.status, "failed")
        diff = service.compare(first.run_id, second.run_id)
        self.assertEqual(diff["changed_assertions"], 1)

    def test_failed_assertion_marks_failed(self):
        store = FakeStore()
        service = TrialService(store)
        service.create_trial(
            TrialSpec(
                trial_id="t1",
                name="mapping smoke",
                assertions=({"name": "mapping", "kind": "range", "path": "mapping_rate", "min": 0.8},),
            )
        )
        run = service.submit("t1")
        result = service.execute(run.run_id, {"mapping_rate": 0.41})
        self.assertEqual(result.status, "failed")
        self.assertFalse(result.assertions[0].passed)

    def test_core_does_not_import_business(self):
        for path in (ROOT / "services" / "harness").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for forbidden in ("services.claims", "services.review", "services.arbitration", "services.watch"):
                self.assertNotIn(forbidden, text)

    def test_list_trials_uses_one_query(self):
        rows = [
            {
                "trial_id": "t1",
                "name": "one",
                "fixture_ref": "",
                "agent_ref": "",
                "assertions": [],
                "tool_policy": {},
                "snapshot_policy": {},
            },
            {
                "trial_id": "t2",
                "name": "two",
                "fixture_ref": "",
                "agent_ref": "",
                "assertions": [],
                "tool_policy": {},
                "snapshot_policy": {},
            },
        ]
        pg = _Connection([rows])
        with mock.patch("services.harness.store.harness_connection", return_value=pg), \
             mock.patch("services.harness.store.set_search_path"):
            trials = HarnessStore().list_trials()
        self.assertEqual([trial.trial_id for trial in trials], ["t1", "t2"])
        self.assertEqual(len(pg.calls), 1)

    def test_trace_query_uses_after_seq_and_limit(self):
        pg = _Connection([
            [{"seq": 11, "kind": "tool", "payload": {}, "created_at": "now"}]
        ])
        with mock.patch("services.harness.store.harness_connection", return_value=pg), \
             mock.patch("services.harness.store.set_search_path"):
            rows = HarnessStore().list_trace("run_1", after_seq=10, limit=2)
        self.assertEqual(rows[0]["seq"], 11)
        sql, params = pg.calls[0]
        self.assertIn("seq > %s", sql)
        self.assertIn("LIMIT %s", sql)
        self.assertEqual(params, ("run_1", 10, 2))

    def test_operation_timings_cover_harness_service_methods(self):
        store = FakeStore()
        service = TrialService(store)
        service.create_trial(TrialSpec("t1", "timing"))
        env = {
            f"SCIPAL_HARNESS_LATENCY_BUDGET_{name.upper()}_MS": "1000"
            for name in ("submit", "get_run", "get_trace", "replay", "compare")
        }
        with mock.patch.dict(os.environ, env):
            first = service.submit("t1")
            self.assertEqual(service.last_operation_timing["operation"], "submit")
            service.get_run(first.run_id)
            self.assertEqual(service.last_operation_timing["operation"], "get_run")
            service.trace(first.run_id)
            self.assertEqual(service.last_operation_timing["operation"], "get_trace")
            service.replay(first.run_id)
            self.assertEqual(service.last_operation_timing["operation"], "replay")
            second = service.submit("t1")
            service.compare(first.run_id, second.run_id)
            self.assertEqual(service.last_operation_timing["operation"], "compare")
            self.assertEqual(service.last_operation_timing["budget_ms"], 1000.0)
            self.assertFalse(service.last_operation_timing["budget_exceeded"])


if __name__ == "__main__":
    unittest.main()
