"""Harness TrialService (H1). No MCP, no agent runtime."""
from __future__ import annotations

import uuid

from typing import Any

from services.harness.compare import compare_runs
from services.harness.contracts import HarnessError, Snapshot, TraceEvent, TrialRun, TrialSpec
from services.harness.evaluator import evaluate
from services.harness.store import HarnessStore


class TrialService:
    def __init__(self, store: HarnessStore | None = None) -> None:
        self.store = store or HarnessStore()

    def create_trial(self, spec: TrialSpec) -> TrialSpec:
        return self.store.create_trial(spec)

    def create_snapshot(self, snapshot: Snapshot) -> Snapshot:
        return self.store.create_snapshot(snapshot)

    def submit(self, trial_id: str, *, snapshot_id: str = "", idempotency_key: str = "") -> TrialRun:
        if not self.store.get_trial(trial_id):
            raise HarnessError(f"trial not found: {trial_id}")
        return self.store.create_run(trial_id, snapshot_id=snapshot_id, idempotency_key=idempotency_key)

    def list_trials(self) -> list[TrialSpec]:
        return self.store.list_trials()

    def get_run(self, run_id: str) -> TrialRun | None:
        return self.store.get_run(run_id)

    def cancel(self, run_id: str) -> TrialRun | None:
        return self.store.cancel(run_id)

    def execute(self, run_id: str, actual: Any, *, trace: tuple[TraceEvent, ...] = ()) -> TrialRun:
        """H1 local execution: evaluate supplied actual output, no agent runtime."""
        run = self.store.get_run(run_id)
        if not run:
            raise HarnessError(f"run not found: {run_id}")
        if run.status == "cancelled":
            raise HarnessError("run is cancelled")
        trial = self.store.get_trial(run.trial_id)
        if not trial:
            raise HarnessError(f"trial not found: {run.trial_id}")
        self.store.mark_running(run_id)
        for event in trace:
            self.store.add_trace(run_id, event)
        assertions = evaluate(trial.assertions, actual)
        passed = all(item.passed for item in assertions)
        status = "completed" if passed else "failed"
        result = {"passed": passed, "actual": actual}
        self.store.add_trace(
            run_id,
            TraceEvent(len(trace) + 1, "assertion", {"passed": passed, "count": len(assertions)}),
        )
        return self.store.finish_run(run_id, status=status, result=result, assertions=assertions)

    def trace(self, run_id: str) -> list[dict[str, Any]]:
        return self.store.list_trace(run_id)

    def replay(self, run_id: str, actual: Any = None, *, trace: tuple[TraceEvent, ...] = ()) -> TrialRun:
        original = self.store.get_run(run_id)
        if not original:
            raise HarnessError(f"run not found: {run_id}")
        replayed = self.store.create_run(
            original.trial_id,
            snapshot_id=original.snapshot_id,
            idempotency_key=f"replay:{run_id}:{uuid.uuid4().hex[:8]}",
        )
        if actual is not None:
            return self.execute(replayed.run_id, actual, trace=trace)
        return replayed

    def compare(self, left_run_id: str, right_run_id: str) -> dict[str, Any]:
        left = self.store.get_run(left_run_id)
        right = self.store.get_run(right_run_id)
        if not left or not right:
            raise HarnessError("both runs are required")
        return compare_runs(left, right)
