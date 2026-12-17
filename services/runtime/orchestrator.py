"""P0.9: deterministic DAG orchestrator and plugin invoker.

No DSH dependency: registry + PluginRunner are local, in-process components.
"""
from __future__ import annotations

import heapq
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass, field, replace
from typing import Any, Iterable

from services.plugins import PluginRegistry, PluginRunner
from services.plugins.audit import plugin_audit_event
from services.plugins.contracts import PluginExecutionError, PluginManifest


class OrchestrationError(ValueError):
    pass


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
        items = list(invocations)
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
                results[invocation.invocation_id] = PluginResult(
                    invocation_id=invocation.invocation_id,
                    status="skipped",
                    correlation_id=invocation.correlation_id,
                    error=f"dependency not succeeded: {blocked}",
                )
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
        future = executor.submit(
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
        )
