"""Publication port for approved viewpoints.

Arbitration must call this boundary instead of writing viewpoint tables.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def publish_viewpoint(conn, *, proposal: dict[str, Any], actor: str) -> str:
    """Create an approved viewpoint and queue its index event in one transaction."""
    viewpoint_id = uuid4()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO publication.viewpoint_entries
           (viewpoint_id,proposal_id,workspace_id,claim_id,title,claim_text,evidence_root_id,
            evidence_hash,approved_by,approved_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (viewpoint_id, proposal["proposal_id"], proposal.get("workspace_id") or "ws_default", proposal["claim_id"], proposal["title"],
         proposal["claim_text"], proposal["evidence_root_id"], proposal["evidence_hash"], actor, now),
    )
    conn.execute(
        """INSERT INTO publication.viewpoint_outbox(event_id,viewpoint_id,workspace_id,event_type,status)
           VALUES (%s,%s,%s,'index','queued')""",
        (uuid4(), viewpoint_id, proposal.get("workspace_id") or "ws_default"),
    )
    return str(viewpoint_id)
