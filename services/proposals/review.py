"""Batch proposal review with per-item transactions and idempotency."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from psycopg.rows import dict_row

from services.artifacts.viewpoints import publish_viewpoint
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event

MAX_ITEMS = 100
ACTIONS = {"approve", "reject"}


def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _normalize(item) for key, item in value.items()}
    if isinstance(value, list):
        return sorted((_normalize(item) for item in value), key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
    return value


def _hash(value: Any) -> str:
    raw = json.dumps(_normalize(value), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _item_hash(action: str, proposal_id: str) -> str:
    return _hash({"action": action, "proposal_id": proposal_id})


def _item_result(status: str, **extra: Any) -> dict:
    return {"status": status, **extra}


def _blocked(conn, *, batch_op_id, proposal_id, action, reason, actor, code, message, item_hash, workspace_id: str = "ws_default") -> dict:
    now = datetime.now(timezone.utc).isoformat()
    result = {"ok": False, "error_code": code, "message": message, "status": "blocked"}
    conn.execute(
        """INSERT INTO proposal_operations
           (operation_id,batch_op_id,proposal_id,action,request_hash,result_status,result_json)
           VALUES (%s,%s,%s,%s,%s,'blocked',%s::jsonb)
           ON CONFLICT (batch_op_id,proposal_id) DO NOTHING""",
        (uuid4(), batch_op_id, proposal_id, action, item_hash, json.dumps(result, ensure_ascii=False)),
    )
    conn.execute(
        """INSERT INTO proposal_audit
           (audit_id,workspace_id,batch_op_id,proposal_id,evidence_root_id,action,result,
            from_state,to_state,reason,actor_id,created_at,metadata)
           VALUES (%s,%s,%s,%s,'',%s,'blocked',NULL,NULL,%s,%s,%s,%s::jsonb)
           ON CONFLICT (audit_id) DO NOTHING""",
        (uuid4(), workspace_id, batch_op_id, proposal_id, action, reason, actor, now,
         json.dumps({"error_code": code, "message": message}, ensure_ascii=False)),
    )
    append_audit(conn, new_event(
        workspace_id=workspace_id,
        aggregate_type="proposal", aggregate_id=proposal_id, action=action, result="blocked",
        actor_id=actor, reason=reason, batch_op_id=batch_op_id,
        metadata={"error_code": code, "message": message},
    ))
    return result


def _process_item(conn, *, batch_op_id, action, item, actor) -> dict:
    proposal_id = str(item.get("proposal_id") or "")
    item_hash = _item_hash(action, proposal_id)
    reason = str(item.get("reason") or "").strip()
    row = conn.execute("SELECT * FROM claim_proposals WHERE proposal_id=%s FOR UPDATE", (proposal_id,)).fetchone()
    if not row:
        return _blocked(conn, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action, reason=reason,
                        actor=actor, code="PROPOSAL_NOT_FOUND", message="proposal not found", item_hash=item_hash)
    proposal = dict(row)
    workspace_id = str(proposal.get("workspace_id") or "ws_default")
    expected_state = str(item.get("expected_state") or "pending_review")
    if expected_state != "pending_review" or proposal["state"] != "pending_review":
        return _blocked(conn, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action, reason=reason,
                        actor=actor, code="STATE_CONFLICT", workspace_id=workspace_id, message=f"current state: {proposal['state']}",
                        item_hash=item_hash)
    expected_version = item.get("expected_state_version")
    if expected_version is not None and int(expected_version) != int(proposal["state_version"]):
        return _blocked(conn, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action, reason=reason,
                        actor=actor, code="STATE_CONFLICT", workspace_id=workspace_id, message="state version mismatch", item_hash=item_hash)
    evidence = conn.execute("SELECT root_node_id, tree_hash FROM proposal_evidence WHERE proposal_id=%s", (proposal_id,)).fetchone()
    if not evidence or evidence["root_node_id"] != proposal["evidence_root_id"] or evidence["tree_hash"] != proposal["evidence_hash"]:
        return _blocked(conn, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action, reason=reason,
                        actor=actor, code="EVIDENCE_INVALID", workspace_id=workspace_id, message="evidence root/hash mismatch", item_hash=item_hash)
    task = conn.execute("SELECT status FROM regeneration_tasks WHERE parent_proposal_id=%s", (proposal_id,)).fetchone()
    if task:
        return _blocked(conn, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action, reason=reason,
                        actor=actor, code="REGEN_IN_FLIGHT", workspace_id=workspace_id, message=f"regeneration task: {task['status']}",
                        item_hash=item_hash)
    if action == "reject" and not reason:
        return _blocked(conn, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action, reason=reason,
                        actor=actor, code="MISSING_REASON", workspace_id=workspace_id, message="reject reason is required", item_hash=item_hash)
    now = datetime.now(timezone.utc).isoformat()
    audit_id = uuid4()
    task_id = None
    viewpoint_id = None
    if action == "approve":
        viewpoint_id = publish_viewpoint(conn, proposal=proposal, actor=actor)
        conn.execute(
            """UPDATE claim_proposals SET state='approved',state_version=state_version+1,
               decided_by=%s,decided_at=%s,approved_viewpoint_id=%s,updated_at=now()
               WHERE proposal_id=%s AND state='pending_review'""",
            (actor, now, viewpoint_id, proposal_id),
        )
        status = "approved"
    else:
        task_id = uuid4()
        conn.execute(
            """INSERT INTO regeneration_tasks
               (task_id,workspace_id,parent_proposal_id,batch_op_id,status,evidence_snapshot_hash)
               VALUES (%s,%s,%s,%s,'queued',%s)
               ON CONFLICT (task_id) DO NOTHING""",
            (task_id, workspace_id, proposal_id, batch_op_id, proposal["evidence_hash"]),
        )
        conn.execute(
            """UPDATE claim_proposals SET state='rejected',state_version=state_version+1,
               review_note=%s,decided_by=%s,decided_at=%s,updated_at=now()
               WHERE proposal_id=%s AND state='pending_review'""",
            (reason, actor, now, proposal_id),
        )
        status = "rejected"
    conn.execute(
        """INSERT INTO proposal_audit
           (audit_id,workspace_id,batch_op_id,task_id,proposal_id,parent_proposal_id,
            evidence_root_id,action,result,from_state,to_state,reason,actor_id,created_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'succeeded','pending_review',%s,%s,%s,%s)
           ON CONFLICT (audit_id) DO NOTHING""",
        (audit_id, workspace_id, batch_op_id, task_id, proposal_id, proposal["parent_proposal_id"],
         proposal["evidence_root_id"], action, status, reason, actor, now),
    )
    append_audit(conn, new_event(
        workspace_id=workspace_id,
        aggregate_type="proposal", aggregate_id=proposal_id, action=action, result="succeeded",
        actor_id=actor, before={"state": "pending_review"}, after={"state": status},
        reason=reason, evidence_root_id=proposal["evidence_root_id"],
        batch_op_id=batch_op_id, task_id=str(task_id) if task_id else "",
    ))
    result = {"ok": True, "from_state": "pending_review", "to_state": status,
              "audit_id": str(audit_id), "status": status, "task_id": str(task_id) if task_id else None,
              "viewpoint_id": str(viewpoint_id) if viewpoint_id else None}
    conn.execute(
        """INSERT INTO proposal_operations
           (operation_id,batch_op_id,proposal_id,action,request_hash,result_status,result_json)
           VALUES (%s,%s,%s,%s,%s,'succeeded',%s::jsonb)
           ON CONFLICT (batch_op_id, proposal_id) DO NOTHING""",
        (uuid4(), batch_op_id, proposal_id, action, item_hash, json.dumps(result, ensure_ascii=False)),
    )
    return result


def review_batch(*, batch_op_id: str, action: str, items: list[dict], actor: str = "human", workspace_id: str = "ws_default") -> dict:
    if action not in ACTIONS:
        raise ValueError("action must be approve or reject")
    if not items or len(items) > MAX_ITEMS:
        raise ValueError(f"items must contain 1..{MAX_ITEMS} entries")
    ids = [str(item.get("proposal_id") or "") for item in items]
    if any(not item for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("proposal_id is required and must be unique within a batch")
    if not batch_op_id:
        raise ValueError("batch_op_id is required")
    UUID(batch_op_id)
    canonical = sorted(
        [{"proposal_id": str(i.get("proposal_id") or ""), "expected_state_version": i.get("expected_state_version"), "reason": str(i.get("reason") or "")} for i in items],
        key=lambda item: item["proposal_id"],
    )
    batch_hash = _hash({"action": action, "items": canonical})
    results = []
    with core_connection() as pg:
        pg.row_factory = dict_row
        set_search_path(pg, "claims")
        inserted = pg.execute(
            """INSERT INTO proposal_batches(batch_op_id,workspace_id,actor_id,action,request_hash,item_count)
               VALUES (%s,%s,%s,%s,%s,%s)
               ON CONFLICT (batch_op_id) DO NOTHING RETURNING batch_op_id""",
            (batch_op_id, workspace_id, actor, action, batch_hash, len(items)),
        ).fetchone()
        if not inserted:
            existing = pg.execute("SELECT request_hash FROM proposal_batches WHERE batch_op_id=%s", (batch_op_id,)).fetchone()
            if not existing or existing["request_hash"] != batch_hash:
                raise ValueError("IDEMPOTENCY_MISMATCH")
        pg.commit()
    for item in items:
        proposal_id = str(item.get("proposal_id") or "")
        item_hash = _item_hash(action, proposal_id)
        with core_connection() as pg:
            pg.row_factory = dict_row
            set_search_path(pg, "claims")
            op = pg.execute(
                "SELECT request_hash,result_json FROM proposal_operations WHERE batch_op_id=%s AND proposal_id=%s",
                (batch_op_id, proposal_id),
            ).fetchone()
            if op:
                if op["request_hash"] != item_hash:
                    results.append({"proposal_id": proposal_id, "ok": False, "error_code": "IDEMPOTENCY_MISMATCH",
                                    "message": "same batch/proposal with different payload"})
                else:
                    result = dict(op["result_json"])
                    result["replayed"] = True
                    results.append({"proposal_id": proposal_id, **result})
                continue
            try:
                result = _process_item(pg, batch_op_id=batch_op_id, action=action, item=item, actor=actor)
                pg.commit()
                results.append({"proposal_id": proposal_id, **result, "replayed": False})
            except Exception as exc:  # noqa: BLE001
                pg.rollback()
                with core_connection() as err_pg:
                    err_pg.row_factory = dict_row
                    set_search_path(err_pg, "claims")
                    blocked = _blocked(err_pg, batch_op_id=batch_op_id, proposal_id=proposal_id, action=action,
                                       reason=str(item.get("reason") or ""), actor=actor,
                                       code="INTERNAL_ERROR", message=str(exc)[:300], item_hash=item_hash)
                    err_pg.commit()
                results.append({"proposal_id": proposal_id, **blocked, "replayed": False})
    succeeded = sum(1 for result in results if result.get("ok"))
    return {"batch_op_id": batch_op_id, "action": action,
            "summary": {"total": len(results), "succeeded": succeeded, "failed": len(results) - succeeded},
            "results": results}
