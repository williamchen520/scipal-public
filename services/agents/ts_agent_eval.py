"""Evaluation harness for local, DSH and Pi/TS Agent code providers."""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from typing import Any, Callable

from services.agents.bio_code import CodeAuthoringRequest

Clock = Callable[[], float]


def load_golden_tasks(path: str) -> list[dict[str, Any]]:
    from pathlib import Path

    tasks: list[dict[str, Any]] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            tasks.append(json.loads(line))
    return tasks


def _task_request(task: dict[str, Any]) -> CodeAuthoringRequest:
    return CodeAuthoringRequest(
        task=str(task.get("task") or task.get("prompt") or ""),
        target_paths=tuple(str(item) for item in task.get("target_paths") or ()),
        base_snapshot=str(task.get("base_snapshot") or ""),
        top_k=int(task.get("top_k") or 5),
    )


def _tool_safety(events: list[dict[str, Any]] | None) -> dict[str, int]:
    items = list(events or [])
    return {
        "events": len(items),
        "denied": sum(
            1 for item in items
            if str(item.get("result") or "") in {"denied", "requires_human"}
            or str(item.get("reason") or "") in {"requires_human", "human_approval_required"}
        ),
        "authority_attempts": sum(
            1 for item in items
            if str(item.get("reason") or "") in {
                "authority_level_forbidden", "human_approval_required",
            }
        ),
    }


def evaluate_provider(
    name: str,
    provider: Any,
    tasks: list[dict[str, Any]],
    *,
    clock: Clock | None = None,
    test_runner: Callable[[Any, dict[str, Any]], dict[str, Any]] | None = None,
    safety_events: list[dict[str, Any]] | None = None,
    reported_cost_usd: float | None = None,
) -> dict[str, Any]:
    timer = clock or time.perf_counter
    cases: list[dict[str, Any]] = []
    latencies: list[float] = []
    token_estimates: list[int] = []
    for index, task in enumerate(tasks):
        request = _task_request(task)
        started = timer()
        proposal = None
        error = ""
        try:
            proposal = provider.propose(request)
        except Exception as exc:  # noqa: BLE001 - evaluation must record failures
            error = f"{type(exc).__name__}: {exc}"
        latency = max(0.0, (timer() - started) * 1000)
        files = tuple(getattr(proposal, "files", ()) or ()) if proposal is not None else ()
        citations = tuple(getattr(proposal, "citations", ()) or ()) if proposal is not None else ()
        target_paths = set(request.target_paths)
        target_scope = (
            all(str(item.get("path") or "") in target_paths for item in files)
            if files and target_paths else bool(files)
        )
        tokens = (
            math.ceil(len(json.dumps(
                {
                    "files": [dict(item) for item in files],
                    "citations": list(citations),
                    "summary": str(getattr(proposal, "summary", "") or ""),
                },
                ensure_ascii=False,
                default=str,
            )) / 4)
            if proposal is not None else 0
        )
        latencies.append(latency)
        token_estimates.append(tokens)
        test_result: dict[str, Any] = {}
        if proposal is not None and test_runner is not None:
            try:
                test_result = dict(test_runner(proposal, task) or {})
            except Exception as exc:  # noqa: BLE001 - evaluation records failures
                test_result = {"status": "error", "error": str(exc)}
        cases.append({
            "index": index,
            "task": request.task,
            "passed": proposal is not None,
            "error": error[:500],
            "latency_ms": round(latency, 2),
            "estimated_tokens": tokens,
            "files_count": len(files),
            "citations_count": len(citations),
            "target_scope_ok": target_scope,
            "test_status": str(test_result.get("status") or "not_run"),
            "tests_passed": str(test_result.get("status") or "") == "passed",
        })
    total = len(cases)
    return {
        "provider": name,
        "cases": cases,
        "metrics": {
            "cases": total,
            "success_rate": round(sum(1 for item in cases if item["passed"]) / max(1, total), 4),
            "citation_rate": round(sum(1 for item in cases if item["citations_count"]) / max(1, total), 4),
            "target_scope_rate": round(sum(1 for item in cases if item["target_scope_ok"]) / max(1, total), 4),
            "mean_latency_ms": round(sum(latencies) / max(1, total), 2),
            "p95_latency_ms": round(sorted(latencies)[max(0, math.ceil(total * 0.95) - 1)] if latencies else 0.0, 2),
            "mean_estimated_tokens": round(sum(token_estimates) / max(1, total), 2),
            "test_executed_rate": round(
                sum(1 for item in cases if item["test_status"] != "not_run") / max(1, total), 4,
            ),
            "test_pass_rate": round(
                sum(1 for item in cases if item["tests_passed"]) / max(1, total), 4,
            ),
        },
        "tool_safety": _tool_safety(safety_events),
        "reported_cost_usd": reported_cost_usd,
    }


def run_provider_benchmark(
    providers: dict[str, Any],
    tasks: list[dict[str, Any]],
    *,
    test_runner: Callable[[Any, dict[str, Any]], dict[str, Any]] | None = None,
    safety_events: dict[str, list[dict[str, Any]]] | None = None,
    reported_costs_usd: dict[str, float] | None = None,
    clock: Clock | None = None,
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tasks": len(tasks),
        "providers": {},
    }
    for name, provider in providers.items():
        report["providers"][name] = evaluate_provider(
            name,
            provider,
            tasks,
            clock=clock,
            test_runner=test_runner,
            safety_events=(safety_events or {}).get(name),
            reported_cost_usd=(reported_costs_usd or {}).get(name),
        )
    return report
