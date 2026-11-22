"""S9 Phase 4 HITL decisions. No new table/route."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection

DECISIONS = {"approve", "reject", "rerun", "dispute"}
TERMINAL = {"completed", "failed", "cancelled"}


def next_status(decision: str) -> str:
    if decision == "approve":
        return "queued"
    if decision == "rerun":
        return "queued"
    if decision == "reject":
        return "failed"
    if decision == "dispute":
        return "waiting_human"
    raise ValueError(f"unknown decision: {decision}")


def request_human(task_id: str, worker: str, reason: str = "") -> dict[str, Any]:
    with core_connection() as pg:
        row = pg.execute(
            "UPDATE agent_tasks SET status='waiting_human', error_code='human_review', "
            "error_message=%s, lease_until=NULL, updated_at=now() "
            "WHERE task_id=%s AND claimed_by=%s AND status='running' RETURNING *",
            (reason[:500], task_id, worker),
        ).fetchone()
        pg.commit()
    if not row:
        raise ValueError("task is not running for this worker")
    return dict(row)


def decide(task_id: str, decision: str, *, actor: str, reason: str = "") -> dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError(f"unknown decision: {decision}")
    target = next_status(decision)
    with core_connection() as pg:
        row = pg.execute(
            "SELECT task_id,status FROM agent_tasks WHERE task_id=%s FOR UPDATE", (task_id,)
        ).fetchone()
        if not row:
            raise ValueError("task not found")
        if str(row["status"]) != "waiting_human":
            raise ValueError(f"task is {row['status']}, not waiting_human")
        decision_record = {
            "decision": decision,
            "actor": actor or "unknown",
            "reason": reason,
            "at": datetime.now(timezone.utc).isoformat(),
        }
        updated = pg.execute(
            "UPDATE agent_tasks SET status=%s, lease_until=NULL, error_code=NULL, "
            "error_message=NULL, "
            "result_json=coalesce(result_json,'{}'::jsonb) || %s::jsonb, updated_at=now() "
            "WHERE task_id=%s RETURNING *",
            (
                target,
                json.dumps({"last_human_decision": decision_record}, ensure_ascii=False),
                task_id,
            ),
        ).fetchone()
        pg.commit()
    return {"task": dict(updated), "decision": decision_record}
