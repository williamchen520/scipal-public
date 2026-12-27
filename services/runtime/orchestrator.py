"""P0.9: deterministic DAG orchestrator and plugin invoker.

No DSH dependency: registry + PluginRunner are local, in-process components.
"""
from __future__ import annotations

import contextvars
import heapq
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass, field, replace
from typing import Any, Iterable

from services.plugins import PluginRegistry, PluginRunner
from services.plugins.audit import plugin_audit_event
from services.plugins.contracts import PluginExecutionError, PluginManifest
from services.runtime.decision_trace import DecisionTraceBuilder


class OrchestrationError(ValueError):
    pass


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 1
    backoff_seconds: float = 0.0
    max_backoff_seconds: float = 30.0

    def __post_init__(self) -> None:
        if int(self.max_attempts) < 1:
            raise OrchestrationError("retry_policy.max_attempts must be >= 1")
        if float(self.backoff_seconds) < 0 or float(self.max_backoff_seconds) < 0:
            raise OrchestrationError("retry backoff must be non-negative")

    def delay_before_attempt(self, attempt: int) -> float:
        if attempt <= 1 or self.backoff_seconds <= 0:
            return 0.0
        return min(
            float(self.backoff_seconds) * (2 ** (attempt - 2)),
            float(self.max_backoff_seconds),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_attempts": self.max_attempts,
            "backoff_seconds": self.backoff_seconds,
            "max_backoff_seconds": self.max_backoff_seconds,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "RetryPolicy":
        data = data or {}
        return cls(
            max_attempts=int(data.get("max_attempts", 1)),
            backoff_seconds=float(data.get("backoff_seconds", 0.0)),
            max_backoff_seconds=float(data.get("max_backoff_seconds", 30.0)),
        )


@dataclass(frozen=True)
class PluginInvocation:
    invocation_id: str
    capability: str
    payload: dict[str, Any]
    depends_on: tuple[str, ...] = ()
    timeout_seconds: float = 30.0
    plugin_id: str = ""
    evidence_refs: tuple[str, ...] = ()
    human_gate: str = ""
    task_id: str = ""
    run_id: str = ""
    correlation_id: str = ""
    execution_backend: str = ""
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    cache_key: str = ""
    idempotency_key: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "invocation_id": self.invocation_id,
            "capability": self.capability,
            "payload": self.payload,
            "depends_on": list(self.depends_on),
            "timeout_seconds": self.timeout_seconds,
            "plugin_id": self.plugin_id,
            "evidence_refs": list(self.evidence_refs),
            "human_gate": self.human_gate,
            "task_id": self.task_id,
            "run_id": self.run_id,
            "correlation_id": self.correlation_id,
            "execution_backend": self.execution_backend,
            "retry_policy": self.retry_policy.to_dict(),
            "cache_key": self.cache_key,
            "idempotency_key": self.idempotency_key,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PluginInvocation":
        return cls(
            invocation_id=str(data.get("invocation_id") or ""),
            capability=str(data.get("capability") or ""),
            payload=dict(data.get("payload") or {}),
            depends_on=tuple(str(item) for item in (data.get("depends_on") or ())),
            timeout_seconds=float(data.get("timeout_seconds", 30.0)),
            plugin_id=str(data.get("plugin_id") or ""),
            evidence_refs=tuple(str(item) for item in (data.get("evidence_refs") or ())),
            human_gate=str(data.get("human_gate") or ""),
            task_id=str(data.get("task_id") or ""),
            run_id=str(data.get("run_id") or ""),
            correlation_id=str(data.get("correlation_id") or ""),
            execution_backend=str(data.get("execution_backend") or ""),
            retry_policy=RetryPolicy.from_dict(data.get("retry_policy")),
            cache_key=str(data.get("cache_key") or ""),
            idempotency_key=str(data.get("idempotency_key") or ""),
        )


def dump_dag(invocations: Iterable[PluginInvocation]) -> list[dict[str, Any]]:
    return [item.to_dict() for item in invocations]


def load_dag(data: Iterable[dict[str, Any]]) -> list[PluginInvocation]:
    return [PluginInvocation.from_dict(item) for item in data]


@dataclass
class PluginResult:
    invocation_id: str
    plugin_id: str = ""
    status: str = "pending"
    outputs: dict[str, Any] = field(default_factory=dict)
    evidence_refs: tuple[str, ...] = ()
    model_metadata: dict[str, Any] = field(default_factory=dict)
    audit_event_id: str = ""
    correlation_id: str = ""
    error: str = ""
    attempts: int = 1
    cached: bool = False
    decision_trace: dict[str, Any] = field(default_factory=dict)


def _trace_builder(invocation: PluginInvocation, *, stage: str = "orchestrator") -> DecisionTraceBuilder:
    trace_id = invocation.run_id or invocation.invocation_id or "orchestrator"
    return DecisionTraceBuilder(
        trace_id=trace_id,
        task_id=invocation.task_id,
        run_id=invocation.run_id,
        stage=stage,
    )


def _trace_for_result(invocation: PluginInvocation, result: PluginResult, *, selected: str = "") -> dict[str, Any]:
    builder = _trace_builder(invocation)
    builder.add_decision(
        "tool_selection",
        selected or result.plugin_id or invocation.plugin_id or invocation.capability or "unresolved",
        reason="plugin selected by orchestrator" if result.plugin_id else "plugin selection recorded",
        source="orchestrator.resolve",
        evidence_refs=invocation.evidence_refs,
    )
    for key in sorted(str(item) for item in invocation.payload if str(item)):
        builder.add_decision(
            "parameter", key,
            reason="provided by plugin invocation payload", source="invocation.payload",
        )
    if invocation.retry_policy.max_attempts > 1 and result.attempts > 1:
        builder.add_decision(
            "retry", f"attempts={result.attempts}/{invocation.retry_policy.max_attempts}",
            reason="result obtained after retry attempts", source="orchestrator.retry",
        )
    if invocation.human_gate:
        builder.add_decision(
            "approval", invocation.human_gate,
            reason="human gate requested", source="invocation",
            evidence_refs=invocation.evidence_refs,
        )
    if result.cached:
        builder.add_decision(
            "policy", "cache_hit",
            reason="reused successful result", source="orchestrator.cache",
        )
    builder.add_decision(
        "result", result.status,
        reason=result.error or "orchestrator completed without error",
        source="orchestrator",
        evidence_refs=invocation.evidence_refs,
    )
    return builder.build().as_dict()


def _extend_trace(
    trace: dict[str, Any],
    invocation: PluginInvocation,
    result: PluginResult,
    *,
    decision_type: str,
    selected: str,
    reason: str,
    source: str,
    evidence_refs: Iterable[str] = (),
) -> dict[str, Any]:
    if not isinstance(trace, dict) or not trace.get("trace_id"):
        return _trace_for_result(invocation, result)
    builder = DecisionTraceBuilder(
        trace_id=str(trace.get("trace_id")),
        task_id=str(trace.get("task_id") or invocation.task_id),
        run_id=str(trace.get("run_id") or invocation.run_id),
        workspace_id=str(trace.get("workspace_id") or ""),
        stage=str(trace.get("stage") or "orchestrator"),
    )
    for step in trace.get("steps") or []:
        if not isinstance(step, dict):
            continue
        try:
            builder.add_decision(
                str(step.get("decision_type") or ""),
                str(step.get("selected") or ""),
                alternatives=step.get("alternatives") or (),
                reason=str(step.get("reason") or ""),
                source=str(step.get("source") or ""),
                evidence_refs=step.get("evidence_refs") or (),
                parameters=step.get("parameters") or {},
                attributes=step.get("attributes") or {},
            )
        except Exception:  # noqa: BLE001 - preserve a usable trace for malformed old rows
            continue
    builder.add_decision(
        decision_type, selected,
        reason=reason, source=source, evidence_refs=evidence_refs,
    )
    return builder.build().as_dict()


def topological_order(invocations: Iterable[PluginInvocation]) -> list[PluginInvocation]:
    """Deterministic Kahn order; raises on duplicates, missing deps or cycles."""
    items = list(invocations)
    by_id: dict[str, PluginInvocation] = {}
    for item in items:
        if item.invocation_id in by_id:
            raise OrchestrationError(f"duplicate invocation_id: {item.invocation_id}")
        by_id[item.invocation_id] = item
    indegree = {item.invocation_id: 0 for item in items}
    outgoing: dict[str, list[str]] = {item.invocation_id: [] for item in items}
    for item in items:
        for dep in item.depends_on:
            if dep not in by_id:
                raise OrchestrationError(
                    f"{item.invocation_id} depends on unknown invocation {dep}"
                )
            indegree[item.invocation_id] += 1
            outgoing[dep].append(item.invocation_id)
    ready = [node for node, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    order: list[PluginInvocation] = []
    while ready:
        node = heapq.heappop(ready)
        order.append(by_id[node])
        for target in sorted(outgoing[node]):
            indegree[target] -= 1
            if indegree[target] == 0:
                heapq.heappush(ready, target)
    if len(order) != len(items):
        raise OrchestrationError("invocation graph contains a cycle")
    return order


class Orchestrator:
    def __init__(
        self,
        registry: PluginRegistry,
        runner: PluginRunner,
        *,
        audit_sink: Any = None,
    ):
        self.registry = registry
        self.runner = runner
        self.audit_sink = audit_sink
        self._cache: dict[str, PluginResult] = {}
        self._idempotency: dict[str, PluginResult] = {}

    def resolve(self, invocation: PluginInvocation) -> PluginManifest:
        if invocation.plugin_id:
            return self.registry.get(invocation.plugin_id)
        matches: list[PluginManifest] = []
        for summary in self.registry.list_plugins():
            manifest = self.registry.get(str(summary["id"]))
            if invocation.capability in {manifest.id, manifest.port, manifest.kind}:
                matches.append(manifest)
        if not matches:
            raise OrchestrationError(
                f"no plugin provides capability: {invocation.capability}"
            )
        return sorted(matches, key=lambda item: item.id)[0]

    def run_dag(
        self,
        invocations: Iterable[PluginInvocation],
        *,
        task_id: str = "",
        correlation_id: str = "",
    ) -> dict[str, Any]:
        items = [
            PluginInvocation.from_dict(item) if isinstance(item, dict) else item
            for item in invocations
        ]
        if task_id or correlation_id:
            items = [
                replace(
                    item,
                    task_id=item.task_id or task_id,
                    correlation_id=item.correlation_id or correlation_id,
                )
                for item in items
            ]
        order = topological_order(items)
        results: dict[str, PluginResult] = {}
        for invocation in order:
            blocked = [
                dep for dep in invocation.depends_on
                if results[dep].status != "succeeded"
            ]
            if blocked:
                skipped = PluginResult(
                    invocation_id=invocation.invocation_id,
                    status="skipped",
                    correlation_id=invocation.correlation_id,
                    error=f"dependency not succeeded: {blocked}",
                )
                skipped.decision_trace = _trace_for_result(invocation, skipped)
                results[invocation.invocation_id] = skipped
                continue
            results[invocation.invocation_id] = self._run_one(invocation)
        ordered = [results[item.invocation_id] for item in order]
        return {
            "ok": all(result.status == "succeeded" for result in ordered),
            "order": [item.invocation_id for item in order],
            "correlation_id": correlation_id,
            "results": ordered,
        }

    def _run_one(self, invocation: PluginInvocation) -> PluginResult:
        cache_key = invocation.cache_key
        if cache_key and cache_key in self._cache:
            cached = replace(
                self._cache[cache_key],
                invocation_id=invocation.invocation_id,
                cached=True,
            )
            cached.decision_trace = _extend_trace(
                cached.decision_trace, invocation, cached,
                decision_type="policy", selected="cache_hit",
                reason="reused successful cached result", source="orchestrator.cache",
            )
            return cached
        idempotency_key = invocation.idempotency_key
        if idempotency_key and idempotency_key in self._idempotency:
            cached = replace(
                self._idempotency[idempotency_key],
                invocation_id=invocation.invocation_id,
                cached=True,
            )
            cached.decision_trace = _extend_trace(
                cached.decision_trace, invocation, cached,
                decision_type="policy", selected="idempotency_hit",
                reason="reused successful result for idempotency key",
                source="orchestrator.idempotency",
            )
            return cached
        attempts = max(1, int(invocation.retry_policy.max_attempts))
        result = PluginResult(invocation_id=invocation.invocation_id)
        for attempt in range(1, attempts + 1):
            if attempt > 1:
                delay = invocation.retry_policy.delay_before_attempt(attempt)
                if delay:
                    time.sleep(delay)
            result = self._run_once(invocation)
            result.attempts = attempt
            if result.status not in {"failed", "timeout"}:
                break
        if result.status in {"failed", "timeout"}:
            result.decision_trace = _trace_for_result(invocation, result)
        elif result.attempts > 1:
            result.decision_trace = _extend_trace(
                result.decision_trace, invocation, result,
                decision_type="retry", selected=f"attempts={result.attempts}",
                reason="succeeded after retry attempts", source="orchestrator.retry",
            )
        if result.status == "succeeded":
            if invocation.human_gate:
                result.decision_trace = _extend_trace(
                    result.decision_trace, invocation, result,
                    decision_type="approval", selected=invocation.human_gate,
                    reason="human gate requested", source="invocation",
                    evidence_refs=invocation.evidence_refs,
                )
            if result.evidence_refs:
                result.decision_trace = _extend_trace(
                    result.decision_trace, invocation, result,
                    decision_type="artifact", selected="evidence_refs",
                    reason=f"{len(result.evidence_refs)} evidence refs attached",
                    source="orchestrator",
                    evidence_refs=result.evidence_refs,
                )
            if cache_key:
                self._cache[cache_key] = result
            if idempotency_key:
                self._idempotency[idempotency_key] = result
        return result

    def _run_once(self, invocation: PluginInvocation) -> PluginResult:
        try:
            manifest = self.resolve(invocation)
        except Exception as exc:  # noqa: BLE001 - recorded for isolation
            return PluginResult(
                invocation_id=invocation.invocation_id,
                status="failed",
                correlation_id=invocation.correlation_id,
                error=f"{type(exc).__name__}: {exc}",
            )
        executor = ThreadPoolExecutor(max_workers=1)
        context = contextvars.copy_context()
        future = executor.submit(
            context.run,
            self.runner.run,
            manifest.id,
            invocation.payload,
            task_id=invocation.task_id,
            correlation_id=invocation.correlation_id,
        )
        try:
            run = future.result(timeout=invocation.timeout_seconds)
        except FutureTimeout:
            executor.shutdown(wait=False)
            return PluginResult(
                invocation_id=invocation.invocation_id,
                plugin_id=manifest.id,
                status="timeout",
                correlation_id=invocation.correlation_id,
                error=f"timeout after {invocation.timeout_seconds}s",
            )
        except PluginExecutionError as exc:
            executor.shutdown(wait=True)
            return PluginResult(
                invocation_id=invocation.invocation_id,
                plugin_id=manifest.id,
                status="failed",
                correlation_id=invocation.correlation_id,
                error=str(exc),
            )
        except Exception as exc:  # noqa: BLE001
            executor.shutdown(wait=True)
            return PluginResult(
                invocation_id=invocation.invocation_id,
                plugin_id=manifest.id,
                status="failed",
                correlation_id=invocation.correlation_id,
                error=f"{type(exc).__name__}: {exc}",
            )
        executor.shutdown(wait=True)
        event = plugin_audit_event(
            run, manifest, evidence_refs=invocation.evidence_refs,
            human_gate=invocation.human_gate,
        )
        if self.audit_sink is not None:
            self.audit_sink(event)
        output = run.output or {}
        output_refs = output.get("evidence_refs") if isinstance(output, dict) else []
        refs = list(invocation.evidence_refs)
        if isinstance(output_refs, list):
            refs.extend(str(item) for item in output_refs)
        return PluginResult(
            invocation_id=invocation.invocation_id,
            plugin_id=manifest.id,
            status="succeeded",
            outputs=dict(output),
            evidence_refs=tuple(dict.fromkeys(refs)),
            model_metadata=dict(event.metadata.get("model") or {}),
            audit_event_id=event.event_id,
            correlation_id=invocation.correlation_id,
            decision_trace=dict(run.decision_trace),
        )
