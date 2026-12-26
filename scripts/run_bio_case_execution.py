#!/usr/bin/env python3
"""B2.3: execute a queued stepwise BioRun and approve its review gates."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def execute_run(
    run_id: str,
    *,
    workspace_id: str = "ws_default",
    actor: str = "human",
) -> dict[str, Any]:
    from services.experiments.bio_runs import get_bio_run
    from services.runtime.bio_workflow import resolve_planned_workflow_contract
    from services.runtime.bio_steps import BioStepRegistry
    from services.runtime.scanpy_runner import ScanpyLocalRunner, ScanpyRunCoordinator

    run = get_bio_run(run_id, workspace_id, actor)
    if run is None:
        raise RuntimeError(f"run not found: {run_id}")
    planned = run.get("planned_json") or {}
    if isinstance(planned, str):
        planned = json.loads(planned)
    data_path = str(planned.get("data_path") or "").strip()
    if not data_path:
        raise RuntimeError("planned_json.data_path is required")
    workflow_contract = resolve_planned_workflow_contract(
        planned,
        str(run.get("workflow_contract_hash") or ""),
    )
    runner = ScanpyLocalRunner(
        os.environ.get("SCIPAL_SCANPY_PYTHON", "python"),
        ROOT / "scripts" / "scanpy_pbmc3k_step.py",
        os.environ.get("SCIPAL_SCANPY_WORK_ROOT", str(ROOT / "logs" / "scanpy_runs" / run_id)),
    )
    steps = BioStepRegistry()
    coordinator = ScanpyRunCoordinator(runner, steps)
    approved: list[str] = []
    for _ in range(20):
        result = coordinator.advance(
            workspace_id,
            run_id,
            workflow_contract,
            data_path,
        )
        status = str(result.get("status") or "")
        if status == "completed":
            break
        if status == "awaiting_approval":
            step_id = str(result.get("waiting_for") or "")
            if not step_id:
                raise RuntimeError("worker is awaiting approval without a step id")
            steps.approve_step(
                workspace_id,
                actor,
                run_id,
                step_id,
                {"rationale": "B2 deterministic approval for a public PBMC3K demo"},
            )
            approved.append(step_id)
            continue
        raise RuntimeError(f"unexpected run status: {status}")
    else:
        raise RuntimeError("run did not complete within the gate loop")
    final = get_bio_run(run_id, workspace_id, actor)
    step_rows = steps.list_steps(workspace_id, run_id)
    return {
        "ok": bool(final and final.get("status") == "completed"),
        "stage": "execution",
        "run_id": run_id,
        "status": final.get("status") if final else "",
        "approved_steps": [
            str(step.get("step_id") or "")
            for step in step_rows
            if step.get("gate_status") == "approved"
        ],
        "steps": len(step_rows),
        "checkpoints": len(steps.list_checkpoints(workspace_id, run_id)),
        "next": "run metrics/artifacts and computed evidence still pending under B2",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--workspace-id", default="ws_default")
    parser.add_argument("--actor", default="human")
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "bio_case_execution_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = execute_run(args.run_id, workspace_id=args.workspace_id, actor=args.actor)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
