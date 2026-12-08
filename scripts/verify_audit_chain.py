"""Verify the unified audit_events HMAC chain (LOG-09)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.audit.chain import verify_workspace  # noqa: E402
from services.db.pg_pool import core_connection  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", default="", help="limit to one workspace")
    args = parser.parse_args()

    with core_connection() as conn:
        if args.workspace:
            workspaces = [args.workspace]
        else:
            rows = conn.execute(
                "SELECT DISTINCT workspace_id FROM public.audit_events ORDER BY workspace_id"
            ).fetchall()
            workspaces = [str(row["workspace_id"]) for row in rows]
        results = [verify_workspace(conn, workspace) for workspace in workspaces]

    ok = all(item["ok"] for item in results)
    print(json.dumps({"ok": ok, "workspaces": results}, ensure_ascii=False, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
