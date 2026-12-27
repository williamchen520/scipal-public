"""Plugin runner: schema validation + JSONL provenance.

M0 is trusted in-process execution. The contract already separates input/output
from the core so a subprocess adapter can be added without changing callers.
"""

from __future__ import annotations
from services.security.enforcement import require_service_authorization

import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import jsonschema

from .contracts import (
    PluginExecutionError,
    PluginManifest,
    PluginRun,
    new_run_id,
    now_utc,
)
from .registry import PluginRegistry
from .audit import plugin_audit_event
from services.observability.execution_metrics import record_execution
from services.runtime.decision_trace import DecisionTraceBuilder

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RUN_LOG = PROJECT_ROOT / "logs" / "plugin_runs.jsonl"


class PluginRunner:
    def __init__(
        self,
        registry: PluginRegistry,
        *,
        run_log: str | Path | None = None,
        audit_sink: Callable[[Any], None] | None = None,
    ):
        self.registry = registry
        self.run_log = Path(run_log) if run_log is not None else DEFAULT_RUN_LOG
        self.audit_sink = audit_sink

    def run(
        self,
        plugin_id: str,
        payload: Dict[str, Any],
        *,
        dataset_hash: str = "",
        seed: Optional[int] = None,
        config: Optional[Dict[str, Any]] = None,
        task_id: str = "",
        correlation_id: str = "",
    ) -> PluginRun:
        require_service_authorization("write")
        manifest: PluginManifest = self.registry.get(plugin_id)
        port = self.registry.get_port(manifest.port)
        config = config or {}
        started_at = now_utc()
        started = time.perf_counter()
        output: Optional[Dict[str, Any]] = None
        error: Optional[str] = None

        try:
            jsonschema.validate(instance=payload, schema=port.input_schema)
            adapter = self.registry.load_adapter(plugin_id)
            result = adapter.run(payload)
            if not isinstance(result, dict):
                raise PluginExecutionError("adapter.run() must return a dict")
            jsonschema.validate(instance=result, schema=port.output_schema)
            output = result
        except jsonschema.ValidationError as exc:
            error = f"schema: {exc.message}"
        except Exception as exc:  # noqa: BLE001 - recorded as a failed run
            error = f"{type(exc).__name__}: {exc}"

        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        run = PluginRun(
            run_id=new_run_id(),
            plugin_id=manifest.id,
            plugin_version=manifest.version,
            port=manifest.port,
            dataset_hash=dataset_hash,
            seed=seed,
            config=config,
            task_id=task_id,
            correlation_id=correlation_id,
            input=payload,
            output=output,
            latency_ms=latency_ms,
            error=error,
            started_at=started_at,
        )
        builder = DecisionTraceBuilder(
            trace_id=run.run_id,
            task_id=task_id,
            run_id=run.run_id,
            stage="plugin",
        )
        builder.add_decision(
            "tool_selection", manifest.id,
            reason="plugin id selected by caller", source="plugin_registry",
        )
        for key in sorted(str(item) for item in payload if str(item)):
            builder.add_decision(
                "parameter", key,
                reason="provided by plugin invocation payload", source="plugin_input",
            )
        for key in sorted(str(item) for item in config if str(item)):
            builder.add_decision(
                "parameter", key,
                reason="provided by plugin configuration", source="plugin_config",
            )
        builder.add_decision(
            "result", "failed" if error else "succeeded",
            reason=error or "output schema validated", source="plugin_runner",
        )
        run.decision_trace = builder.build().as_dict()
        self._append(run)
        record_execution(
            kind="plugin",
            status="failed" if error else "succeeded",
            duration_ms=latency_ms,
            task_id=task_id,
            run_id=run.run_id,
            plugin_id=manifest.id,
            attributes={
                "correlation_id": correlation_id,
                "port": manifest.port,
            },
        )
        if self.audit_sink is not None:
            self.audit_sink(plugin_audit_event(run, manifest))
        if error:
            raise PluginExecutionError(f"{plugin_id}: {error}") from None
        return run

    def _append(self, run: PluginRun) -> None:
        self.run_log.parent.mkdir(parents=True, exist_ok=True)
        with self.run_log.open("a", encoding="utf-8") as handle:
            handle.write(run.to_json() + "\n")
