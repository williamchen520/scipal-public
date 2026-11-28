#!/usr/bin/env python3
"""Compare claims.claim_cards with legacy public.claim_cards during soak."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection  # noqa: E402


def snapshot(conn, table: str) -> dict:
    row = conn.execute(
        f"""SELECT count(*) AS n,
                   coalesce(md5(string_agg(claim_id || ':' || claim_text, '|' ORDER BY claim_id)), '') AS digest
            FROM {table}"""
    ).fetchone()
    latest = conn.execute(f"SELECT max(updated_at) AS t FROM {table}").fetchone()["t"]
    return {"table": table, "count": row["n"], "digest": row["digest"], "latest": str(latest) if latest else None}


def main() -> int:
    with core_connection() as conn:
        current = snapshot(conn, "claims.claim_cards")
        try:
            legacy = snapshot(conn, "public.claim_cards")
        except Exception:
            legacy = None
    if legacy is None:
        print(json.dumps({"status": "legacy_removed", "current": current}, ensure_ascii=False, indent=2))
        return 0
    if current["count"] != legacy["count"]:
        status = "diverged"
    elif current["digest"] == legacy["digest"]:
        status = "in_sync"
    elif (current["latest"] or "") >= (legacy["latest"] or ""):
        status = "legacy_stale"
    else:
        status = "legacy_written"
    result = {
        "status": status,
        "current": current,
        "legacy": legacy,
        "note": "legacy_stale is expected during soak; legacy_written means old writes still occur",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if status in {"in_sync", "legacy_stale"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
