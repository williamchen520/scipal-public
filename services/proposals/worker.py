"""Regeneration worker: lease, retry, child-draft idempotency."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from psycopg.rows import dict_row

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.proposals.drafts import create_draft


def next_status(attempt: int, max_attempts: int) -> str:
    return "dead" if attempt >= max_attempts else "queued"


def claim_task(worker_id: str, *, lease_seconds: int = 300, conn=None) -> dict | None:
    owns = conn is None
    if owns:
        conn = core_connection()
    conn.row_factory = dict_row
    try:
        set_search_path(conn, "claims")
        task = conn.execute(
            """SELECT * FROM regeneration_tasks
               WHERE status='queued'
                  OR (status='running' AND lease_until < now())
               ORDER BY created_at
               FOR UPDATE SKIP LOCKED LIMIT 1"""
        ).fetchone()
        if not task:
            return None
        task = dict(task)
        conn.execute(
            """UPDATE regeneration_tasks
               SET status='running', attempt=attempt+1, worker_id=%s,
                   lease_until=now() + (%s * interval '1 second'), updated_at=now()
               WHERE task_id=%s""",
            (worker_id, lease_seconds, task["task_id"]),
        )
        if owns:
            conn.commit()
        task["status"] = "running"
        task["attempt"] = int(task["attempt"]) + 1
        return task
    finally:
        if owns:
            conn.close()


def _audit(conn, *, task, evidence_root_id: str, result: str, reason: str, actor: str) -> None:
    conn.execute(
        """INSERT INTO proposal_audit
           (audit_id,workspace_id,batch_op_id,task_id,proposal_id,parent_proposal_id,
            evidence_root_id,action,result,from_state,to_state,reason,actor_id,created_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,'regenerate',%s,'rejected','rejected',%s,%s,%s)""",
        (uuid4(), task.get("workspace_id") or "ws_default", task.get("batch_op_id"), task["task_id"], task["parent_proposal_id"],
         task["parent_proposal_id"], evidence_root_id, result, reason, actor,
         datetime.now(timezone.utc).isoformat()),
    )


def run_once(worker_id: str = "worker", *, conn=None) -> dict | None:
    owns = conn is None
    if owns:
        claimed = claim_task(worker_id)
        if not claimed:
            return None
        task = claimed
        conn = core_connection()
    else:
        conn = conn
        task = claim_task(worker_id, conn=conn)
        if not task:
            return None
    conn.row_factory = dict_row
    try:
        set_search_path(conn, "claims")
        parent = conn.execute("SELECT * FROM claim_proposals WHERE proposal_id=%s", (task["parent_proposal_id"],)).fetchone()
        if not parent or parent["state"] != "rejected":
            raise ValueError("parent proposal is not rejected")
        existing = conn.execute(
            "SELECT draft_id FROM proposal_drafts WHERE parent_proposal_id=%s AND origin='regeneration'",
            (task["parent_proposal_id"],),
        ).fetchone()
        if existing:
            conn.execute("UPDATE regeneration_tasks SET status='succeeded', child_draft_id=%s, lease_until=NULL, updated_at=now() WHERE task_id=%s", (existing["draft_id"], task["task_id"]))
            _audit(conn, task=task, evidence_root_id=parent["evidence_root_id"], result="succeeded", reason="child draft already exists", actor=worker_id)
            if owns:
                conn.commit()
            return {"task_id": str(task["task_id"]), "child_draft_id": str(existing["draft_id"]), "replayed": True}
        draft = create_draft(
            claim_id=parent["claim_id"], title=parent["title"], claim_text=parent["claim_text"],
            claim_type=parent["claim_type"], evidence_root_id=parent["evidence_root_id"],
            evidence_tree=parent["evidence_tree"], origin="regeneration",
            root_proposal_id=str(parent["root_proposal_id"]), parent_proposal_id=str(parent["proposal_id"]),
            actor=worker_id, conn=conn,
        )
        conn.execute(
            "UPDATE regeneration_tasks SET status='succeeded', child_draft_id=%s, lease_until=NULL, updated_at=now() WHERE task_id=%s",
            (draft["draft_id"], task["task_id"]),
        )
        _audit(conn, task=task, evidence_root_id=parent["evidence_root_id"], result="succeeded", reason="regeneration draft created", actor=worker_id)
        if owns:
            conn.commit()
        return {"task_id": str(task["task_id"]), "child_draft_id": draft["draft_id"], "replayed": False}
    except Exception as exc:  # noqa: BLE001
        if owns:
            conn.rollback()
        if task:
            with core_connection() as err:
                err.row_factory = dict_row
                set_search_path(err, "claims")
                current = err.execute("SELECT attempt,max_attempts FROM regeneration_tasks WHERE task_id=%s", (task["task_id"],)).fetchone()
                status = next_status(int(current["attempt"]), int(current["max_attempts"])) if current else "failed"
                err.execute("UPDATE regeneration_tasks SET status=%s,last_error=%s,lease_until=NULL,updated_at=now() WHERE task_id=%s", (status, str(exc)[:500], task["task_id"]))
                parent_row = err.execute("SELECT evidence_root_id FROM claim_proposals WHERE proposal_id=%s", (task["parent_proposal_id"],)).fetchone()
                _audit(err, task=task, evidence_root_id=(parent_row["evidence_root_id"] if parent_row else ""), result="blocked", reason=str(exc)[:500], actor=worker_id)
                err.commit()
            return {"task_id": str(task["task_id"]), "error": str(exc), "status": status}
        raise
    finally:
        if owns:
            conn.close()
