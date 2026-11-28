"""Harness runner (H3): claim queued runs and execute an adapter."""
from __future__ import annotations

from services.harness.adapters.base import ExecutionAdapter
from services.harness.contracts import TraceEvent, TrialRun
from services.harness.evaluator import evaluate
from services.harness.store import HarnessStore


class TrialRunner:
    def __init__(self, store: HarnessStore, adapter: ExecutionAdapter) -> None:
        self.store = store
        self.adapter = adapter

    def run_once(self, run_id: str = "") -> TrialRun | None:
        run = self.store.claim_queued(run_id)
        if not run:
            return None
        trial = self.store.get_trial(run.trial_id)
        if not trial:
            return self.store.finish_run(run.run_id, status="failed", error="trial not found")
        snapshot = self.store.get_snapshot(run.snapshot_id) if run.snapshot_id else None
        try:
            result = self.adapter.execute(trial, snapshot)
        except Exception as exc:  # noqa: BLE001
            self.store.add_trace(run.run_id, TraceEvent(1, "error", {"message": str(exc)[:500]}))
            return self.store.finish_run(run.run_id, status="failed", error=f"{type(exc).__name__}: {exc}")
        for event in result.trace:
            self.store.add_trace(run.run_id, event)
        assertions = evaluate(trial.assertions, result.actual)
        passed = all(item.passed for item in assertions)
        self.store.add_trace(
            run.run_id,
            TraceEvent(len(result.trace) + 1, "assertion", {"passed": passed, "count": len(assertions)}),
        )
        return self.store.finish_run(
            run.run_id,
            status="completed" if passed else "failed",
            result={"passed": passed, "actual": result.actual},
            assertions=assertions,
        )

    def run_queued(self, limit: int = 10) -> list[TrialRun]:
        results: list[TrialRun] = []
        for _ in range(max(1, limit)):
            run = self.run_once()
            if run is None:
                break
            results.append(run)
        return results
