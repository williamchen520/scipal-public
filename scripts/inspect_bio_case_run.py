#!/usr/bin/env python3
"""B2.2: inspect a BioRun and report its current execution state."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def inspect_run(run_id: str, *, workspace_id: str = "ws_default", actor: str = "human") -> dict[str, Any]:
    from services.experiments.bio_runs import get_bio_run

    run = get_bio_run(run_id, workspace_id, actor)
    if not run:
        raise RuntimeError(f"run not found: {run_id}")
    planned = run.get("planned_json") or {}
    if isinstance(planned, str):
        try:
            planned = json.loads(planned)
        except ValueError:
            planned = {}
    metrics = run.get("metrics_json") or {}
    if isinstance(metrics, str):
        try:
            metrics = json.loads(metrics)
        except ValueError:
            metrics = {}
    artifacts = run.get("artifact_refs") or []
    if isinstance(artifacts, str):
        try:
            artifacts = json.loads(artifacts)
        except ValueError:
            artifacts = []
    return {
        "stage": "inspect_run",
        "run_id": run.get("run_id"),
        "status": run.get("status"),
        "workspace_id": run.get("workspace_id"),
        "case_id": run.get("case_id"),
        "task_graph_id": run.get("task_graph_id"),
        "tool": {
            "tool_id": run.get("tool_id"),
            "tool_version": run.get("tool_version"),
        },
        "planned_keys": sorted(planned.keys()) if isinstance(planned, dict) else [],
        "parameter_stale_check": (
            (planned.get("parameter_stale_check") or {}).get("status")
            if isinstance(planned, dict)
            else ""
        ),
        "metrics": sorted(metrics.keys()) if isinstance(metrics, dict) else [],
        "artifact_count": len(artifacts) if isinstance(artifacts, list) else 0,
        "events": [
            {"kind": event.get("kind"), "created_at": event.get("created_at")}
            for event in run.get("events") or []
        ],
        "next": "execution / computed evidence still pending under B2",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--workspace-id", default="ws_default")
    parser.add_argument("--actor", default="human")
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "bio_run_inspection_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = inspect_run(args.run_id, workspace_id=args.workspace_id, actor=args.actor)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
