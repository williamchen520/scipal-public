#!/usr/bin/env python3
"""B2.4: hydrate run metrics/artifacts from checkpoints and attach computed evidence."""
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


def hydrate_run(
    run_id: str,
    *,
    workspace_id: str = "ws_default",
    actor: str = "human",
) -> dict[str, Any]:
    from services.claims.service import create_claim
    from services.db.pg_pool import core_connection
    from services.db.tenant_pilot import set_search_path
    from services.experiments.bio_runs import get_bio_run
    from services.runtime.bio_evidence import attach_computed_from_run
    from services.runtime.bio_steps import BioStepRegistry

    steps = BioStepRegistry()
    step_rows = steps.list_steps(workspace_id, run_id)
    checkpoints = steps.list_checkpoints(workspace_id, run_id)
    if not step_rows or not checkpoints:
        raise RuntimeError("run has no steps/checkpoints to hydrate")
    metrics: dict[str, Any] = {}
    for step in step_rows:
        metrics.update(step.get("metrics") or {})
    metrics.pop("output_sha256", None)
    final = step_rows[-1]
    after = final.get("metrics", {}).get("after") or {}
    metrics["n_obs"] = int(after.get("n_obs") or 0)
    metrics["n_vars"] = int(after.get("n_vars") or 0)
    artifact_refs = checkpoints[-1].get("artifact_refs") or []
    with core_connection() as pg:
        set_search_path(pg, "public")
        pg.execute(
            "UPDATE experiment_runs SET metrics_json=%s::jsonb, artifact_refs=%s::jsonb, "
            "actual_json=%s::jsonb, updated_at=now() WHERE workspace_id=%s AND run_id=%s",
            (
                json.dumps(metrics, ensure_ascii=False),
                json.dumps(artifact_refs, ensure_ascii=False),
                json.dumps({"status": "completed", "hydrated_from": "bio_run_steps"}, ensure_ascii=False),
                workspace_id,
                run_id,
            ),
        )
        pg.commit()
    run = get_bio_run(run_id, workspace_id, actor)
    if not run:
        raise RuntimeError("run disappeared after hydration")
    claim_text = "PBMC3K Scanpy workflow completed with recorded checkpoint artifacts."
    claim_id = create_claim(
        data={
            "workspace_id": workspace_id,
            "title": "B2 PBMC3K computed run evidence",
            "claim_text": claim_text,
            "claim_type": "empirical",
            "status": "draft",
            "scope": "working",
            "confidence": 0.5,
            "qualifiers": {"run_id": run_id, "source": "B2"},
        },
        actor=actor,
    )
    artifact_id = str((artifact_refs[0] if artifact_refs else {}).get("artifact_id") or "")
    if not artifact_id:
        raise RuntimeError("final checkpoint has no artifact id")
    claim = attach_computed_from_run(
        claim_id,
        run,
        {
            "metric": "n_clusters",
            "artifact_id": artifact_id,
            "relation": "supports",
            "rationale": "B2 PBMC3K workflow completed and produced checkpoint artifacts",
            "strength": 0.5,
        },
        actor=actor,
    )
    return {
        "ok": True,
        "stage": "computed_evidence",
        "run_id": run_id,
        "claim_id": claim_id,
        "metric": "n_clusters",
        "metric_value": metrics.get("n_clusters"),
        "artifact_id": artifact_id,
        "artifact_count": len(artifact_refs),
        "evidence_count": len(claim.get("evidence") or []),
        "next": "human review/decision remains pending for the draft claim",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--workspace-id", default="ws_default")
    parser.add_argument("--actor", default="human")
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "bio_case_evidence_2026-12-23.json"),
    )
    args = parser.parse_args(argv)
    report = hydrate_run(args.run_id, workspace_id=args.workspace_id, actor=args.actor)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
