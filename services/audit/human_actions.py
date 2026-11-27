"""S6 read-only human action ledger."""
from __future__ import annotations

import json
from typing import Any

from services.db.pg_pool import core_connection


def normalize_action(*, actor: str, action: str, target: str, at: str, source: str, detail: Any = None) -> dict[str, Any]:
    return {
        "actor": actor or "unknown",
        "action": action,
        "target": target,
        "at": at,
        "source": source,
        "detail": detail if isinstance(detail, (dict, list, str)) else {},
    }


def collect(limit: int = 500) -> dict[str, Any]:
    with core_connection() as pg:
        roles = {
            str(row["user_id"]): str(row["role"])
            for row in pg.execute("SELECT user_id,role FROM memberships").fetchall()
        }
        rows: list[dict[str, Any]] = []
        for row in pg.execute(
            "SELECT claim_id,action,actor,created_at FROM claims.claim_card_events "
            "WHERE actor IS NOT NULL AND actor <> '' ORDER BY created_at DESC LIMIT %s",
            (limit,),
        ).fetchall():
            rows.append(normalize_action(actor=str(row["actor"]), action=str(row["action"]), target=str(row["claim_id"]), at=str(row["created_at"]), source="claim_event"))
        for row in pg.execute(
            "SELECT project_id,paper_id,decision,editor,created_at FROM adjudications ORDER BY created_at DESC LIMIT %s",
            (limit,),
        ).fetchall():
            rows.append(normalize_action(actor=str(row["editor"] or ""), action=f"adjudicate:{row['decision']}", target=str(row["paper_id"]), at=str(row["created_at"]), source="adjudication", detail={"project_id": row["project_id"]}))
        for row in pg.execute(
            "SELECT project_id,actor,action,target,created_at FROM review_events ORDER BY created_at DESC LIMIT %s",
            (limit,),
        ).fetchall():
            rows.append(normalize_action(actor=str(row["actor"] or ""), action=str(row["action"]), target=str(row["target"] or row["project_id"]), at=str(row["created_at"]), source="review_event"))
        for row in pg.execute(
            "SELECT import_id,created_by,status,created_at FROM import_sessions ORDER BY created_at DESC LIMIT %s",
            (limit,),
        ).fetchall():
            rows.append(normalize_action(actor=str(row["created_by"] or ""), action=f"import:{row['status']}", target=str(row["import_id"]), at=str(row["created_at"]), source="import_session"))
        for row in pg.execute(
            "SELECT event_id,event_type,payload,created_at FROM audit_event ORDER BY created_at DESC LIMIT %s",
            (limit,),
        ).fetchall():
            payload = row["payload"]
            if isinstance(payload, str):
                try:
                    payload = json.loads(payload)
                except ValueError:
                    payload = {}
            actor = str((payload or {}).get("actor") or (payload or {}).get("user_id") or "")
            rows.append(normalize_action(actor=actor, action=str(row["event_type"]), target=str(row["event_id"]), at=str(row["created_at"]), source="audit_event", detail=payload))
    for row in rows:
        row["role"] = roles.get(row["actor"], "unknown")
    return {
        "actions": sorted(rows, key=lambda item: item["at"], reverse=True)[:limit],
        "count": len(rows),
        "roles": roles,
        "limits": ["Read-only; role enforcement is not implemented."],
    }
