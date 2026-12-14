#!/usr/bin/env python3
"""Verify audit_events writes inside a transaction, then roll back."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection  # noqa: E402
from services.governance.audit import append_audit, new_event  # noqa: E402


def main() -> int:
    event = new_event(
        workspace_id="ws_default",
        aggregate_type="system",
        aggregate_id="audit-write-smoke",
        action="smoke",
        result="succeeded",
        actor_id="system",
        reason="M4a write-path verification; rolled back",
    )
    with core_connection() as conn:
        append_audit(conn, event)
        found = conn.execute("SELECT count(*) AS n FROM public.audit_events WHERE event_id=%s", (event.event_id,)).fetchone()["n"]
        conn.rollback()
    print(json.dumps({"ok": found == 1, "written": found, "rolled_back": True, "event_id": event.event_id}, ensure_ascii=False))
    return 0 if found == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
