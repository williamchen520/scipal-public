"""S9 Phase 4 HITL decisions. No new table/route."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from services.governance.audit import append_audit, new_event
from services.governance.personal_approval import actor_is_human, self_approval_event
from services.db.pg_pool import core_connection

DECISIONS = {"approve", "reject", "rerun", "dispute"}
TERMINAL = {"completed", "failed", "cancelled"}
DECISION_RESULTS = {
    "approve": "approved",
    "reject": "rejected",
    "rerun": "queued",
    "dispute": "disputed",
}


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


def validate_personal_self_approval(
    decision: str,
    actor: str,
    created_by: str,
    requested: bool,
) -> bool:
    if not requested:
        return False
    if decision != "approve":
        raise ValueError("personal_self_approval is only valid for approve")
    if not actor_is_human(actor):
        raise ValueError("agent actor cannot self-approve")
    if not actor or not created_by or actor != created_by:
        raise ValueError("personal_self_approval requires the task creator as actor")
    return True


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


def decide(
    task_id: str,
    decision: str,
    *,
    actor: str,
    reason: str = "",
    personal_self_approval: bool = False,
) -> dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError(f"unknown decision: {decision}")
    if not actor_is_human(actor):
        raise ValueError("agent actor cannot decide")
    target = next_status(decision)
    with core_connection() as pg:
        row = pg.execute(
            "SELECT task_id,status,created_by,run_id FROM agent_tasks "
            "WHERE task_id=%s FOR UPDATE",
            (task_id,),
        ).fetchone()
        if not row:
            raise ValueError("task not found")
        if str(row["status"]) != "waiting_human":
            raise ValueError(f"task is {row['status']}, not waiting_human")
        self_approval = validate_personal_self_approval(
            decision, actor or "", str(row.get("created_by") or ""), bool(personal_self_approval)
        )
        decision_id = "dec_" + uuid.uuid4().hex[:16]
        decision_record = {
            "decision_id": decision_id,
            "decision": decision,
            "actor": actor or "unknown",
            "reason": reason,
            "personal_self_approval": self_approval,
            "at": datetime.now(timezone.utc).isoformat(),
        }
        pg.execute(
            "INSERT INTO agent_task_decisions "
            "(decision_id,task_id,decision,actor,reason,personal_self_approval) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (
                decision_id, task_id, decision,
                decision_record["actor"], reason, self_approval,
            ),
        )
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
        run_id = str(row.get("run_id") or "")
        workspace_id = os.environ.get("SCIPAL_DEFAULT_WORKSPACE_ID", "ws_default")
        if self_approval:
            event = self_approval_event(
                actor=str(actor),
                action="agent_task.approve",
                target=task_id,
                workspace_id=workspace_id,
                task_id=task_id,
                run_id=run_id,
                correlation_id=run_id or task_id,
                decision_id=decision_id,
            )
        else:
            event = new_event(
                workspace_id=workspace_id,
                aggregate_type="human_decision",
                aggregate_id=task_id,
                action=f"agent_task.{decision}",
                result=DECISION_RESULTS[decision],
                actor_id=str(actor),
                task_id=task_id,
                run_id=run_id,
                correlation_id=run_id or task_id,
                reason=reason,
                metadata={
                    "decision": decision,
                    "decision_id": decision_id,
                    "personal_self_approval": False,
                    "human_gate": "agent_task",
                },
            )
        append_audit(pg, event)
        pg.commit()
    return {"task": dict(updated), "decision": decision_record}


def list_decisions(task_id: str) -> list[dict[str, Any]]:
    with core_connection() as pg:
        return [
            dict(row)
            for row in pg.execute(
                "SELECT decision_id,task_id,decision,actor,reason,personal_self_approval,created_at "
                "FROM agent_task_decisions WHERE task_id=%s ORDER BY created_at",
                (task_id,),
            ).fetchall()
        ]
