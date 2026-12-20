#!/usr/bin/env python3
"""Record a Package Workbench decision JSON into the audit chain."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.governance.code_audit import record_code_review_decision
from services.governance.personal_approval import actor_is_human
from scripts.build_package_workbench_bundle import bundle_digest


def record_decision(
    decision_path: str | Path, *, workspace_id: str, actor: str,
    plan_path: str | Path | None = None, bundle_path: str | Path | None = None,
    task_id: str = "", run_id: str = "",
) -> str:
    decision: dict[str, Any] = json.loads(
        Path(decision_path).read_text(encoding="utf-8-sig")
    )
    if decision.get("decision") not in {"approved", "rejected"}:
        raise ValueError("decision must be approved or rejected")
    if not actor_is_human(actor):
        raise ValueError("human actor is required")
    if bundle_path:
        bundle = json.loads(Path(bundle_path).read_text(encoding="utf-8"))
        computed = bundle_digest(bundle)
        declared = str(decision.get("bundle_digest") or "")
        if declared and declared != computed:
            raise ValueError("decision bundle_digest does not match bundle")
        decision["bundle_digest"] = computed
    plan = None
    if plan_path:
        plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    return record_code_review_decision(
        workspace_id=workspace_id, actor=actor,
        decision=decision, plan=plan,
        task_id=task_id, run_id=run_id,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", required=True)
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--plan", default="")
    parser.add_argument("--bundle", default="")
    parser.add_argument("--task-id", default="")
    parser.add_argument("--run-id", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    event_id = record_decision(
        args.decision, workspace_id=args.workspace_id, actor=args.actor,
        plan_path=args.plan or None, bundle_path=args.bundle or None,
        task_id=args.task_id, run_id=args.run_id,
    )
    if args.json:
        print(json.dumps({"event_id": event_id, "persisted_to_audit_chain": True}))
    else:
        print(f"CODE_REVIEW_RECORDED event_id={event_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
