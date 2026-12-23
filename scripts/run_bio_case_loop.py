#!/usr/bin/env python3
"""B2.1: create a BioCase, approve a task graph, and queue one BioRun."""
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


def run_case_loop(
    *,
    workspace_id: str = "ws_default",
    actor: str = "human",
    tool_id: str = "scanpy-pbmc3k",
    tool_version: str = "0.1.1",
    execution_mode: str = "straight_through",
    data_path: str = "",
) -> dict[str, Any]:
    from services.experiments.bio_runs import create_bio_run
    from services.runtime.bio_cases import BioCaseRegistry

    registry = BioCaseRegistry()
    case = registry.create_case(
        workspace_id,
        actor,
        {
            "title": "B2 BioAgent case loop",
            "objective": "Track a BioCase from approved task graph to queued BioRun.",
            "assay": "PBMC3K",
            "organism": "Homo sapiens",
            "data_class": "public",
            "context": {"source": "B2 single-user validation"},
        },
    )
    case_id = str(case.get("case_id") or "")
    graph = registry.create_task_graph(
        workspace_id,
        actor,
        {
            "case_id": case_id,
            "graph": {
                "nodes": [
                    {
                        "node_id": "scanpy_qc",
                        "tool_id": tool_id,
                        "tool_version": tool_version,
                    }
                ],
                "edges": [],
            },
        },
    )
    task_graph_id = str(graph.get("task_graph_id") or "")
    approved = registry.approve_task_graph(workspace_id, actor, task_graph_id)
    run_payload = {
        "case_id": case_id,
        "task_graph_id": task_graph_id,
        "plan_hash": str(approved.get("plan_hash") or ""),
        "tool_id": tool_id,
        "tool_version": tool_version,
        "title": "B2 BioAgent run",
        "parameters": {},
        "data_class": "public",
        "execution_mode": execution_mode,
    }
    if data_path:
        run_payload["data_path"] = data_path
    run = create_bio_run(workspace_id, actor, run_payload)
    return {
        "ok": bool(case_id and task_graph_id and run.get("run_id")),
        "stage": "queue_run",
        "case": {"case_id": case_id, "status": case.get("status")},
        "task_graph": {
            "task_graph_id": task_graph_id,
            "status": approved.get("status"),
            "plan_hash": approved.get("plan_hash"),
        },
        "run": {
            "run_id": run.get("run_id"),
            "status": run.get("status"),
            "tool_id": run.get("tool_id"),
            "tool_version": run.get("tool_version"),
        },
        "next": "run execution, inspection and computed evidence still pending under B2",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-id", default="ws_default")
    parser.add_argument("--actor", default="human")
    parser.add_argument("--tool-id", default="scanpy-pbmc3k")
    parser.add_argument("--tool-version", default="0.1.1")
    parser.add_argument("--execution-mode", default="straight_through")
    parser.add_argument("--data-path", default="")
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "bio_case_loop_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = run_case_loop(
        workspace_id=args.workspace_id,
        actor=args.actor,
        tool_id=args.tool_id,
        tool_version=args.tool_version,
        execution_mode=args.execution_mode,
        data_path=args.data_path,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
