"""Harness-driven live code-model quality regression."""
from __future__ import annotations

import hashlib
import inspect
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from code_rag.implement import build_prompt
from services.agents.ts_agent_eval import load_golden_tasks
from services.harness.adapters.code_model import CodeModelAdapter, TestRunner
from services.harness.contracts import Snapshot, TrialSpec
from services.harness.service import TrialService
from services.harness.store import HarnessStore

Clock = Callable[[], float]

QUALITY_METRICS = (
    "success_rate",
    "citation_rate",
    "target_scope_rate",
    "test_executed_rate",
    "test_pass_rate",
)


class CodeModelQualityError(ValueError):
    def __init__(self, message: str, code: str = "code_model_quality_error") -> None:
        super().__init__(message)
        self.code = code


def _slug(value: str) -> str:
    text = re.sub(r"[^a-z0-9_.-]+", "_", str(value).lower()).strip("_")
    return text[:48] or "model"


def _assertion_rows(assertions: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [
        {
            "name": item.name,
            "kind": item.kind,
            "passed": bool(item.passed),
            "reason": item.reason,
        }
        for item in assertions
    ]


def quality_metrics(actuals: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(actuals)
    latencies = [float(item.get("latency_ms") or 0.0) for item in actuals]
    tokens = [float(item.get("estimated_tokens") or 0.0) for item in actuals]
    passed_tests = sum(1 for item in actuals if item.get("tests_passed"))
    execution = sum(1 for item in actuals if item.get("test_executed"))
    return {
        "cases": total,
        "success_rate": round(
            sum(1 for item in actuals if item.get("status") == "proposed")
            / max(1, total),
            4,
        ),
        "citation_rate": round(
            sum(1 for item in actuals if int(item.get("citations_count") or 0) > 0)
            / max(1, total),
            4,
        ),
        "target_scope_rate": round(
            sum(1 for item in actuals if item.get("target_scope_ok"))
            / max(1, total),
            4,
        ),
        "test_executed_rate": round(execution / max(1, total), 4),
        "test_pass_rate": round(passed_tests / max(1, total), 4),
        "mean_latency_ms": round(sum(latencies) / max(1, total), 2),
        "p95_latency_ms": round(
            sorted(latencies)[max(0, math.ceil(total * 0.95) - 1)]
            if latencies else 0.0,
            2,
        ),
        "mean_estimated_tokens": round(sum(tokens) / max(1, total), 2),
    }


def _suite_assertions(baseline: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    thresholds = baseline.get("thresholds") or {}
    assertions: list[dict[str, Any]] = []
    for metric in QUALITY_METRICS:
        if metric in thresholds:
            assertions.append({
                "name": metric,
                "kind": "metric_range",
                "path": metric,
                "min": float(thresholds[metric]),
                "max": 1.0,
            })
    if baseline.get("max_mean_latency_ms") is not None:
        assertions.append({
            "name": "mean_latency_ms",
            "kind": "metric_range",
            "path": "mean_latency_ms",
            "max": float(baseline["max_mean_latency_ms"]),
        })
    return tuple(assertions)


def run_code_model_quality_regression(
    provider: Any,
    *,
    tasks_path: str | Path,
    baseline: dict[str, Any],
    store: Any | None = None,
    test_runner: TestRunner | None = None,
    clock: Clock | None = None,
    image_digest: str = "",
    max_repairs: int | None = None,
) -> dict[str, Any]:
    """Run live-model tasks and suite quality assertions through Harness."""
    path = Path(tasks_path).expanduser().resolve()
    if not path.is_file():
        raise CodeModelQualityError(
            f"quality task file not found: {path}", "tasks_not_found"
        )
    tasks = load_golden_tasks(str(path))
    if not tasks:
        raise CodeModelQualityError("quality task file is empty", "tasks_empty")
    provider_name = str(getattr(provider, "provider", "") or "")
    model = str(getattr(provider, "model", "") or "")
    expected_provider = str(baseline.get("provider") or "")
    expected_model = str(baseline.get("model") or "")
    if expected_provider and provider_name != expected_provider:
        raise CodeModelQualityError(
            f"provider mismatch: {provider_name!r} != {expected_provider!r}",
            "provider_mismatch",
        )
    if expected_model and model != expected_model:
        raise CodeModelQualityError(
            f"model mismatch: {model!r} != {expected_model!r}",
            "model_mismatch",
        )
    dataset_hash = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    prompt_hash = hashlib.sha256(
        inspect.getsource(build_prompt).encode("utf-8")
    ).hexdigest()
    temperature = float(baseline.get("temperature") or 0.0)
    effective_repairs = (
        max(0, int(max_repairs)) if max_repairs is not None
        else max(0, int(baseline.get("max_repairs") or 0))
    )
    image_part = (
        image_digest.split(":", 1)[-1][:8] if image_digest else "noimage"
    )
    snapshot = Snapshot(
        snapshot_id=(
            f"cmq_{dataset_hash[7:19]}_{prompt_hash[:8]}_{_slug(model)}_{image_part}"
        ),
        dataset_hash=dataset_hash,
        tool_versions={
            "provider": provider_name,
            "model": model,
            "temperature": temperature,
            "sandbox_image": str(baseline.get("sandbox_image") or ""),
            "test_runner": "sandbox" if test_runner is not None else "none",
            "max_repairs": effective_repairs,
        },
        model_ref=f"{provider_name}:{model}",
        prompt_hash="sha256:" + prompt_hash,
        image_digest=image_digest,
        seed=f"temperature={temperature}",
    )
    service = TrialService(store or HarnessStore())
    service.create_snapshot(snapshot)
    tasks_by_id = {
        str(task.get("task_id") or index): task
        for index, task in enumerate(tasks)
    }
    adapter = CodeModelAdapter(
        provider,
        task_loader=lambda trial, _snapshot: tasks_by_id[trial.fixture_ref],
        test_runner=test_runner,
        clock=clock,
        max_repairs=effective_repairs,
    )
    actuals: list[dict[str, Any]] = []
    case_rows: list[dict[str, Any]] = []
    for index, task in enumerate(tasks):
        task_id = str(task.get("task_id") or index)
        trial_id = (
            f"cmq_{dataset_hash[7:15]}_{_slug(task_id)}_{_slug(model)}"
        ).replace("_", "-", 1)
        assertions: list[dict[str, Any]] = [
            {
                "name": "provider",
                "kind": "exact",
                "path": "provider",
                "expected": provider_name,
            },
            {
                "name": "model",
                "kind": "exact",
                "path": "model",
                "expected": model,
            },
            {
                "name": "status",
                "kind": "exact",
                "path": "status",
                "expected": "proposed",
            },
            {
                "name": "target_scope",
                "kind": "exact",
                "path": "target_scope_ok",
                "expected": True,
            },
            {
                "name": "citations",
                "kind": "range",
                "path": "citations_count",
                "min": 1,
            },
        ]
        if test_runner is not None:
            assertions.append({
                "name": "test_executed",
                "kind": "exact",
                "path": "test_executed",
                "expected": True,
            })
        trial = TrialSpec(
            trial_id,
            f"code model quality: {task_id}",
            fixture_ref=task_id,
            agent_ref=f"code_model:{provider_name}",
            assertions=tuple(assertions),
        )
        service.create_trial(trial)
        queued = service.submit(trial_id, snapshot_id=snapshot.snapshot_id)
        execution = adapter.execute(trial, snapshot)
        completed = service.execute(
            queued.run_id, execution.actual, trace=execution.trace
        )
        replayed = service.replay(
            queued.run_id, execution.actual, trace=execution.trace
        )
        replay_diff = service.compare(completed.run_id, replayed.run_id)
        actuals.append(execution.actual)
        case_rows.append({
            "task_id": task_id,
            "task": str(task.get("task") or ""),
            "trial_id": trial_id,
            "run_id": queued.run_id,
            "status": completed.status,
            "provider_status": execution.actual.get("status"),
            "test_status": execution.actual.get("test_status"),
            "tests_passed": execution.actual.get("tests_passed"),
            "initial_test_status": execution.actual.get("initial_test_status"),
            "repair_attempts": execution.actual.get("repair_attempts"),
            "failure_stage": execution.actual.get("failure_stage") or "",
            "error": execution.actual.get("error") or "",
            "test_error": execution.actual.get("test_error") or "",
            "repair_error": execution.actual.get("repair_error") or "",
            "target_scope_ok": execution.actual.get("target_scope_ok"),
            "file_paths": execution.actual.get("file_paths") or [],
            "latency_ms": execution.actual.get("latency_ms"),
            "replay_run_id": replayed.run_id,
            "replay_same": bool(
                replay_diff["same_status"]
                and replay_diff["changed_assertions"] == 0
            ),
            "assertions": _assertion_rows(completed.assertions),
        })
    metrics = quality_metrics(actuals)
    aggregate_actual = {
        "schema": "scipal.harness_code_model_quality_metrics.v1",
        "kind": "code_model_quality_metrics",
        "provider": provider_name,
        "model": model,
        "dataset_hash": dataset_hash,
        "model_ref": snapshot.model_ref,
        **metrics,
    }
    suite_trial_id = (
        f"cmq-suite-{dataset_hash[7:15]}-{_slug(model)}"
    )
    suite_trial = TrialSpec(
        suite_trial_id,
        f"code model quality suite: {path.name}",
        fixture_ref=path.name,
        agent_ref="code_model_quality_suite",
        assertions=_suite_assertions(baseline),
    )
    service.create_trial(suite_trial)
    queued_suite = service.submit(
        suite_trial_id, snapshot_id=snapshot.snapshot_id
    )
    suite_done = service.execute(
        queued_suite.run_id, aggregate_actual
    )
    suite_replayed = service.replay(queued_suite.run_id, aggregate_actual)
    suite_replay_diff = service.compare(
        suite_done.run_id, suite_replayed.run_id
    )
    suite_replay_same = bool(
        suite_replay_diff["same_status"]
        and suite_replay_diff["changed_assertions"] == 0
    )
    cases_replay_same = all(row["replay_same"] for row in case_rows)
    return {
        "schema": "scipal.harness_code_model_quality.v1",
        "status": (
            "passed"
            if suite_done.status == "completed"
            and suite_replay_same
            and cases_replay_same
            else "failed"
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset_hash": dataset_hash,
        "prompt_hash": snapshot.prompt_hash,
        "model_ref": snapshot.model_ref,
        "snapshot_id": snapshot.snapshot_id,
        "provider": provider_name,
        "model": model,
        "temperature": temperature,
        "max_repairs": effective_repairs,
        "metrics": metrics,
        "thresholds": dict(baseline.get("thresholds") or {}),
        "max_mean_latency_ms": baseline.get("max_mean_latency_ms"),
        "suite_trial_id": suite_trial_id,
        "suite_run_id": suite_done.run_id,
        "suite_status": suite_done.status,
        "suite_assertions": _assertion_rows(suite_done.assertions),
        "suite_replay_run_id": suite_replayed.run_id,
        "suite_replay_same": suite_replay_same,
        "suite_replay_changed_assertions": suite_replay_diff["changed_assertions"],
        "cases_replay_same": cases_replay_same,
        "cases": case_rows,
    }
