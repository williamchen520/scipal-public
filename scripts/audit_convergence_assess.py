#!/usr/bin/env python3
"""M4b audit convergence assessment (read-only)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection  # noqa: E402
from services.db.tenant_pilot import set_search_path  # noqa: E402

SOURCES = [
    ("claims.claim_card_events", "claim"),
    ("lib_ws_default.proposal_audit", "proposal"),
    ("publication.artifact_manifest_events", "artifact"),
    ("publication.viewpoint_outbox", "viewpoint_outbox"),
    ("public.audit_events", "unified"),
]


def main() -> int:
    rows = []
    with core_connection() as conn:
        for table, label in SOURCES:
            try:
                count = conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]
                latest = conn.execute(f"SELECT max(created_at) AS t FROM {table}").fetchone()["t"]
                rows.append({"source": label, "table": table, "count": count, "latest": str(latest) if latest else None})
            except Exception as exc:  # noqa: BLE001
                rows.append({"source": label, "table": table, "error": str(exc)})
    result = {
        "schema_version": 1,
        "sources": rows,
        "recommendation": "keep legacy; continue dual-write; migrate only after a cutoff and replay plan",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
