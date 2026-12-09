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
    limit = max(1, min(int(limit), 5000))
    with core_connection() as pg:
        roles = {
            str(row["user_id"]): str(row["role"])
            for row in pg.execute(
                "SELECT user_id,role FROM memberships LIMIT 5000"
            ).fetchall()
        }
        rows = pg.execute(
            """
            SELECT actor,action,target,at,source,detail FROM (
              SELECT actor,action,claim_id::text AS target,created_at AS at,
                     'claim_event' AS source,'{}'::jsonb AS detail
              FROM claims.claim_card_events
              WHERE actor IS NOT NULL AND actor <> ''
              UNION ALL
              SELECT editor AS actor,'adjudicate:' || decision AS action,
                     paper_id::text AS target,created_at AS at,
                     'adjudication' AS source,
                     jsonb_build_object('project_id',project_id) AS detail
              FROM adjudications
              UNION ALL
              SELECT actor,action,target,created_at AS at,'review_event' AS source,
                     '{}'::jsonb AS detail
              FROM review_events
              UNION ALL
              SELECT created_by AS actor,'import:' || status AS action,
                     import_id::text AS target,created_at AS at,
                     'import_session' AS source,'{}'::jsonb AS detail
              FROM import_sessions
              UNION ALL
              SELECT payload->>'actor' AS actor,event_type AS action,
                     event_id::text AS target,created_at AS at,
                     'audit_event' AS source,payload AS detail
              FROM audit_event
            ) events
            ORDER BY at DESC LIMIT %s
            """,
            (limit,),
        ).fetchall()
    actions = []
    for row in rows:
        detail = row["detail"]
        if isinstance(detail, str):
            try:
                detail = json.loads(detail)
            except ValueError:
                detail = {}
        item = normalize_action(
            actor=str(row["actor"] or ""), action=str(row["action"] or ""),
            target=str(row["target"] or ""), at=str(row["at"]),
            source=str(row["source"]), detail=detail,
        )
        actions.append(item)
    for row in actions:
        row["role"] = roles.get(row["actor"], "unknown")
    return {
        "actions": actions,
        "count": len(actions),
        "roles": roles,
        "limits": ["Read-only; role enforcement is not implemented."],
    }
