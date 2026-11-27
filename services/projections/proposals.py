"""Read-only proposal projections for UI consumers (M6a)."""
from __future__ import annotations

from typing import Any

from psycopg.rows import dict_row

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path

MAX_LIMIT = 200


def list_proposals(*, state: str = "pending_review", limit: int = MAX_LIMIT) -> list[dict[str, Any]]:
    safe_limit = max(1, min(int(limit), MAX_LIMIT))
    with core_connection() as conn:
        conn.row_factory = dict_row
        set_search_path(conn, "claims")
        rows = conn.execute(
            """SELECT proposal_id,claim_id,root_proposal_id,parent_proposal_id,version_no,
                      state,state_version,title,claim_text,claim_type,evidence_root_id,
                      created_at,updated_at
               FROM claim_proposals WHERE state=%s ORDER BY updated_at DESC LIMIT %s""",
            (state, safe_limit),
        ).fetchall()
    return [dict(row) for row in rows]
