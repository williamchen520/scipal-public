"""Harness adapter for live code-authoring model quality trials."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Callable

from services.agents.bio_code import CodeAuthoringRequest, CodeRepairRequest
from services.harness.adapters.base import AdapterError, ExecutionResult
from services.harness.contracts import Snapshot, TraceEvent, TrialSpec

TaskLoader = Callable[[TrialSpec, Snapshot | None], dict[str, Any]]
TestRunner = Callable[[Any, dict[str, Any]], dict[str, Any]]
Clock = Callable[[], float]


def _default_loader(trial: TrialSpec, _snapshot: Snapshot | None) -> dict[str, Any]:
    reference = str(trial.fixture_ref or "").strip()
    if not reference:
        raise AdapterError("code-model fixture_ref is required")
    path = Path(reference).expanduser()
    if not path.is_file():
        raise AdapterError(f"code-model fixture not found: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdapterError(f"code-model fixture is invalid: {exc}") from exc
    if not isinstance(value, dict):
        raise AdapterError("code-model fixture must be a JSON object")
    return value


def _target_scope_ok(files: tuple[dict[str, Any], ...], targets: set[str]) -> bool:
    if not files:
        return False
    if not targets:
        return True
    return all(str(item.get("path") or "") in targets for item in files)


def _estimated_tokens(proposal: Any) -> int:
    if proposal is None:
        return 0
    files = tuple(getattr(proposal, "files", ()) or ())
    citations = tuple(getattr(proposal, "citations", ()) or ())
    return math.ceil(
        len(json.dumps(
            {
                "files": [dict(item) for item in files],
                "citations": list(citations),
                "summary": str(getattr(proposal, "summary", "") or ""),
            },
            ensure_ascii=False,
            default=str,
        )) / 4
    )


class CodeModelAdapter:
    """Run one code-authoring task and expose provider/test quality facts."""

    def __init__(
        self,
        provider: Any,
        *,
        task_loader: TaskLoader | None = None,
        test_runner: TestRunner | None = None,
        clock: Clock | None = None,
        max_repairs: int = 0,
    ) -> None:
        self.provider = provider
        self.task_loader = task_loader or _default_loader
        self.test_runner = test_runner
        self.clock = clock or time.perf_counter
        self.max_repairs = max(0, int(max_repairs))

    def execute(
        self,
        trial: TrialSpec,
        snapshot: Snapshot | None = None,
    ) -> ExecutionResult:
        task = self.task_loader(trial, snapshot)
        if not isinstance(task, dict):
            raise AdapterError("code-model task must be an object")
        request = CodeAuthoringRequest(
            task=str(task.get("task") or task.get("prompt") or ""),
            target_paths=tuple(str(item) for item in (task.get("target_paths") or ())),
            base_snapshot=str(task.get("base_snapshot") or ""),
            top_k=int(task.get("top_k") or 5),
        )
        started = self.clock()
        proposal = None
        error = ""
        try:
            proposal = self.provider.propose(request)
        except Exception as exc:  # noqa: BLE001 - live model failures are data
            error = f"{type(exc).__name__}: {exc}"[:500]
        latency_ms = round(max(0.0, (self.clock() - started) * 1000), 2)
        test_result: dict[str, Any] = {"status": "not_run"}
        initial_test_status = "not_run"
        repair_attempts = 0
        repair_error = ""
        if proposal is not None and self.test_runner is not None:
            try:
                test_result = dict(self.test_runner(proposal, task) or {})
            except Exception as exc:  # noqa: BLE001 - runner failures are data
                test_result = {
                    "status": "error",
                    "error": f"{type(exc).__name__}: {exc}"[:500],
                }
            initial_test_status = str(test_result.get("status") or "not_run")
            while (
                str(test_result.get("status") or "") != "passed"
                and repair_attempts < self.max_repairs
                and callable(getattr(self.provider, "repair", None))
            ):
                repair_attempts += 1
                logs = "\n".join(
                    str(item or "")
                    for item in (
                        test_result.get("stderr"),
                        test_result.get("stdout"),
                        test_result.get("error"),
                    )
                    if str(item or "").strip()
                )
                try:
                    repaired = self.provider.repair(CodeRepairRequest(
                        task=request.task,
                        logs=logs[-8000:],
                        files=tuple(proposal.files),
                        target_paths=request.target_paths,
                        base_snapshot=request.base_snapshot,
                        top_k=request.top_k,
                    ))
                    if repaired is not None:
                        proposal = repaired
                    test_result = dict(self.test_runner(proposal, task) or {})
                except Exception as exc:  # noqa: BLE001
                    repair_error = f"{type(exc).__name__}: {exc}"[:500]
                    break
        files = tuple(dict(item) for item in (getattr(proposal, "files", ()) or ()))
        citations = list(getattr(proposal, "citations", ()) or ())
        target_paths = set(request.target_paths)
        test_status = str(test_result.get("status") or "not_run")
        test_executed = test_status not in {"not_run", ""}
        tests_passed = test_status == "passed"
        if error:
            failure_stage = "provider"
        elif test_executed and not tests_passed:
            failure_stage = "tests"
        else:
            failure_stage = ""
        actual = {
            "schema": "scipal.harness_code_model_actual.v1",
            "kind": "code_model_proposal",
            "task_id": str(task.get("task_id") or task.get("id") or ""),
            "task": request.task,
            "provider": str(getattr(self.provider, "provider", "") or ""),
            "model": str(getattr(self.provider, "model", "") or ""),
            "status": "error" if error else "proposed" if proposal is not None else "error",
            "error": error,
            "failure_stage": failure_stage,
            "file_paths": sorted(str(item.get("path") or "") for item in files),
            "files_count": len(files),
            "citations": citations,
            "citations_count": len(citations),
            "target_paths": sorted(target_paths),
            "target_scope_ok": _target_scope_ok(files, target_paths),
            "summary": str(getattr(proposal, "summary", "") or ""),
            "latency_ms": latency_ms,
            "estimated_tokens": _estimated_tokens(proposal),
            "test_status": test_status,
            "initial_test_status": initial_test_status,
            "repair_attempts": repair_attempts,
            "repair_error": repair_error,
            "test_executed": test_executed,
            "tests_passed": tests_passed,
            "test_exit_code": test_result.get("exit_code"),
            "test_error": str(
                test_result.get("error")
                or test_result.get("stderr")
                or test_result.get("stdout")
                or ""
            )[-500:],
        }
        trace = (
            TraceEvent(
                1,
                "code_model_provider",
                {
                    "provider": actual["provider"],
                    "model": actual["model"],
                    "status": actual["status"],
                    "latency_ms": latency_ms,
                    "files_count": actual["files_count"],
                    "failure_stage": failure_stage,
                },
            ),
            TraceEvent(
                2,
                "code_model_tests",
                {
                    "status": test_status,
                    "exit_code": test_result.get("exit_code"),
                    "initial_test_status": initial_test_status,
                    "repair_attempts": repair_attempts,
                    "failure_stage": failure_stage,
                },
            ),
        )
        metrics = {
            "provider": actual["provider"],
            "model": actual["model"],
            "status": actual["status"],
            "latency_ms": latency_ms,
            "estimated_tokens": actual["estimated_tokens"],
            "failure_stage": failure_stage,
            "test_status": test_status,
            "initial_test_status": initial_test_status,
            "repair_attempts": repair_attempts,
        }
        return ExecutionResult(actual, trace=trace, metrics=metrics)
