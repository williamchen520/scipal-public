"""K6.5: resume approved incident repairs from checkpoints automatically."""

from __future__ import annotations

import argparse
import json
import time
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime import bio_steps  # noqa: F401 - registers the resume step factory
from services.runtime.bio_incidents import IncidentRegistry


def pending_resume_incidents(*, workspace_id: str = "", limit: int = 20) -> list[dict[str, Any]]:
    clauses = ["i.status='repair_approved'", "COALESCE(r.rerun_run_id, '') = ''", "r.status='approved'"]
    params: list[Any] = []
    if workspace_id:
        clauses.append("i.workspace_id=%s")
        params.append(workspace_id)
    params.append(max(1, min(int(limit), 100)))
    with core_connection() as pg:
        set_search_path(pg, "public")
        rows = pg.execute(
            "SELECT i.workspace_id, i.incident_id, i.run_id, r.repair_id, r.resume_from_checkpoint, er.owner_user_id "
            "FROM bio_execution_incidents i "
            "JOIN bio_repair_records r ON r.workspace_id=i.workspace_id AND r.incident_id=i.incident_id "
            "LEFT JOIN experiment_runs er ON er.workspace_id=i.workspace_id AND er.run_id=i.run_id "
            "WHERE " + " AND ".join(clauses) + " ORDER BY i.created_at LIMIT %s",
            tuple(params),
        ).fetchall()
    return [dict(row) for row in rows]


def resume_pending(*, workspace_id: str = "", limit: int = 20, registry: IncidentRegistry | None = None) -> list[dict[str, Any]]:
    reg = registry or IncidentRegistry()
    results = []
    for row in pending_resume_incidents(workspace_id=workspace_id, limit=limit):
        actor = str(row.get("owner_user_id") or "incident-worker")
        try:
            result = reg.resume_incident(str(row["workspace_id"]), actor, str(row["incident_id"]), {})
            results.append({"incident_id": row["incident_id"], "ok": True,
                            "run_id": (result.get("run") or {}).get("run_id")})
        except Exception as exc:  # noqa: BLE001
            results.append({"incident_id": row["incident_id"], "ok": False, "error": str(exc)[:500]})
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--workspace-id", default="")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    while True:
        results = resume_pending(workspace_id=args.workspace_id, limit=args.limit)
        print(json.dumps({"resumed": results}, ensure_ascii=False))
        if args.once:
            return 0
        time.sleep(5)


if __name__ == "__main__":
    raise SystemExit(main())
