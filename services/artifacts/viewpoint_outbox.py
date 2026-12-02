"""Process approved viewpoint outbox into the DB FTS index."""
from __future__ import annotations

from typing import Any

from psycopg.rows import dict_row

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


def next_status(attempt: int, max_attempts: int) -> str:
    return "dead" if attempt >= max_attempts else "queued"


def claim_event(worker_id: str, *, lease_seconds: int = 300, conn=None) -> dict | None:
    owns = conn is None
    if owns:
        conn = core_connection()
    conn.row_factory = dict_row
    try:
        set_search_path(conn, "publication")
        event = conn.execute(
            """SELECT * FROM publication.viewpoint_outbox
               WHERE status='queued' OR (status='running' AND lease_until < now())
               ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1"""
        ).fetchone()
        if not event:
            return None
        event = dict(event)
        conn.execute(
            """UPDATE publication.viewpoint_outbox SET status='running',attempts=attempts+1,
               worker_id=%s,lease_until=now() + (%s * interval '1 second'),updated_at=now()
               WHERE event_id=%s""",
            (worker_id, lease_seconds, event["event_id"]),
        )
        if owns:
            conn.commit()
        event["status"] = "running"
        event["attempts"] = int(event["attempts"]) + 1
        return event
    finally:
        if owns:
            conn.close()


def run_once(worker_id: str = "outbox", *, conn=None) -> dict | None:
    owns = conn is None
    event = None
    if owns:
        conn = core_connection()
        event = claim_event(worker_id, conn=conn)
        if not event:
            return None
    else:
        event = claim_event(worker_id, conn=conn)
        if not event:
            return None
    conn.row_factory = dict_row
    try:
        set_search_path(conn, "publication")
        viewpoint = conn.execute("SELECT * FROM publication.viewpoint_entries WHERE viewpoint_id=%s", (event["viewpoint_id"],)).fetchone()
        if not viewpoint:
            raise ValueError("viewpoint not found")
        conn.execute(
            """INSERT INTO publication.viewpoint_index(viewpoint_id,workspace_id,claim_id,title,claim_text,evidence_root_id,evidence_hash,indexed_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,now())
               ON CONFLICT (viewpoint_id) DO UPDATE SET
                 title=EXCLUDED.title, claim_text=EXCLUDED.claim_text,
                 evidence_root_id=EXCLUDED.evidence_root_id, evidence_hash=EXCLUDED.evidence_hash,
                 indexed_at=now()""",
            (viewpoint["viewpoint_id"], viewpoint["workspace_id"], viewpoint["claim_id"],
             viewpoint["title"], viewpoint["claim_text"], viewpoint["evidence_root_id"], viewpoint["evidence_hash"]),
        )
        conn.execute("UPDATE publication.viewpoint_outbox SET status='succeeded',lease_until=NULL,last_error=NULL,updated_at=now() WHERE event_id=%s", (event["event_id"],))
        if owns:
            conn.commit()
        return {"event_id": str(event["event_id"]), "viewpoint_id": str(event["viewpoint_id"]), "status": "succeeded"}
    except Exception as exc:  # noqa: BLE001
        if owns:
            conn.rollback()
        if event:
            with core_connection() as err:
                err.row_factory = dict_row
                set_search_path(err, "publication")
                current = err.execute("SELECT attempts,max_attempts FROM publication.viewpoint_outbox WHERE event_id=%s", (event["event_id"],)).fetchone()
                status = next_status(int(current["attempts"]), int(current["max_attempts"])) if current else "failed"
                err.execute("UPDATE publication.viewpoint_outbox SET status=%s,last_error=%s,lease_until=NULL,updated_at=now() WHERE event_id=%s", (status, str(exc)[:500], event["event_id"]))
                err.commit()
            return {"event_id": str(event["event_id"]), "error": str(exc), "status": status}
        raise
    finally:
        if owns:
            conn.close()
