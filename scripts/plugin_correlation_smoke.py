"""Offline plugin A->B correlation smoke.

Runs two real plugin adapters, then checks that their plugin runs, task trace,
audit envelopes and evidence projection share one correlation_id.
No PostgreSQL or external network call is made.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.governance.audit import new_event  # noqa: E402
from services.plugins import PluginRegistry, PluginRunner  # noqa: E402
from services.rag_control.ledger import _evidence  # noqa: E402
from services.scheduler.task_trace import reconstruct, trace_event  # noqa: E402


def run_smoke() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        registry = PluginRegistry().load()
        runner = PluginRunner(registry, run_log=root / "plugin_runs.jsonl")
        a = runner.run(
            "echo", {"text": "hello"},
            task_id="task_smoke", correlation_id="corr_smoke",
        )
        b = runner.run(
            "claim-verifier-rule",
            {
                "claim": {"claim_id": "c1", "text": "drug improves survival"},
                "evidence": [{"evidence_id": "e1", "quote": "significantly improved"}],
            },
            task_id="task_smoke", correlation_id="corr_smoke",
        )
        trace_event(
            "task_smoke", "plugin_a", run_id="run_smoke", plugin_id="echo",
            correlation_id="corr_smoke", root=root / "trace",
        )
        trace_event(
            "task_smoke", "plugin_b", run_id="run_smoke",
            plugin_id="claim-verifier-rule", correlation_id="corr_smoke",
            root=root / "trace",
        )
        trace = reconstruct("task_smoke", root=root / "trace")
        audit_a = new_event(
            workspace_id="ws_smoke", aggregate_type="plugin", aggregate_id="echo",
            action="run", result="succeeded", actor_id="worker", task_id="task_smoke",
            run_id="run_smoke", plugin_id="echo", correlation_id="corr_smoke",
        )
        audit_b = new_event(
            workspace_id="ws_smoke", aggregate_type="plugin",
            aggregate_id="claim-verifier-rule", action="run", result="succeeded",
            actor_id="worker", task_id="task_smoke", run_id="run_smoke",
            plugin_id="claim-verifier-rule", correlation_id="corr_smoke",
        )
        evidence = _evidence({
            "evidence_id": "ev_smoke", "run_id": "run_smoke", "plan_id": "p1",
            "step_id": "s1", "rag_id": "rag_smoke", "library_id": "", "snapshot": "",
            "source_path": "x.py", "start_line": 1, "end_line": 2,
            "content_hash": "sha256:x", "model_version": "smoke", "score": 0.5,
            "metadata": {}, "task_id": "task_smoke", "plugin_id": "echo",
            "correlation_id": "corr_smoke", "created_at": None,
        })
        plugin_runs = [
            json.loads(line)
            for line in (root / "plugin_runs.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        checks = {
            "plugin_runs_correlated": len(plugin_runs) == 2 and all(
                row["correlation_id"] == "corr_smoke" for row in plugin_runs
            ),
            "plugin_ids_are_distinct": a.plugin_id != b.plugin_id,
            "trace_events_correlated": len(trace["events"]) == 2 and all(
                row["correlation_id"] == "corr_smoke" for row in trace["events"]
            ),
            "trace_plugins_present": {
                row.get("plugin_id") for row in trace["events"]
            } == {"echo", "claim-verifier-rule"},
            "audit_correlated": audit_a.correlation_id == audit_b.correlation_id == "corr_smoke",
            "evidence_correlated": evidence["correlation_id"] == "corr_smoke",
            "task_and_run_ids_present": all(
                row["task_id"] == "task_smoke" and row["run_id"] == "run_smoke"
                for row in trace["events"]
            ),
        }
        return {
            "ok": all(checks.values()),
            "correlation_id": "corr_smoke",
            "plugin_runs": [row["run_id"] for row in plugin_runs],
            "checks": checks,
        }


def main() -> int:
    report = run_smoke()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
