"""P0.6: safe audit event for plugin runs."""
from __future__ import annotations

from typing import Iterable, Any

from services.governance.audit import AuditEvent, new_event

from .contracts import PluginManifest, PluginRun


def plugin_audit_event(
    run: PluginRun,
    manifest: PluginManifest,
    *,
    evidence_refs: Iterable[str] = (),
    human_gate: str = "",
    workspace_id: str = "default",
) -> AuditEvent:
    binding = manifest.model_binding or {}
    result = "failed" if run.error else "succeeded"
    return new_event(
        workspace_id=workspace_id,
        aggregate_type="plugin",
        aggregate_id=run.plugin_id,
        action="plugin.run",
        result=result,
        actor_id="plugin",
        reason=run.error or "",
        task_id=run.task_id,
        run_id=run.run_id,
        plugin_id=run.plugin_id,
        correlation_id=run.correlation_id or run.run_id,
        metadata={
            "plugin_version": run.plugin_version,
            "port": run.port,
            "latency_ms": run.latency_ms,
            "model": {
                "provider": str(binding.get("provider") or ""),
                "model": str(binding.get("model") or ""),
            },
            "evidence_refs": list(evidence_refs),
            "human_gate": human_gate,
            "status": result,
            "decision_trace_digest": str((run.decision_trace or {}).get("digest") or ""),
        },
    )
