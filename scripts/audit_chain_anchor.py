#!/usr/bin/env python3
"""Export verifiable audit-chain heads for external anchoring."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.audit.chain import verify_workspace  # noqa: E402
from services.db.pg_pool import core_connection  # noqa: E402


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(
            ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
        ).strip()
    except Exception:  # noqa: BLE001 - anchoring must not require git
        return ""


def build_anchor(
    results: list[dict[str, Any]],
    *,
    version: str,
    commit: str,
    generated_at: str = "",
) -> dict[str, Any]:
    workspaces = []
    for item in results:
        workspaces.append({
            "workspace_id": str(item.get("workspace_id") or ""),
            "ok": bool(item.get("ok")),
            "head": str(item.get("head") or ""),
            "events": int(item.get("events") or 0),
            "checked": int(item.get("checked") or 0),
            "skipped_legacy": int(item.get("skipped_legacy") or 0),
            "broken_at": item.get("broken_at"),
            "reason": str(item.get("reason") or ""),
        })
    workspaces.sort(key=lambda item: item["workspace_id"])
    payload: dict[str, Any] = {
        "schema": "scipal.audit_chain_anchor.v1",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version": version,
        "commit": commit,
        "ok": all(item["ok"] for item in workspaces),
        "workspaces": workspaces,
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["manifest_sha256"] = digest
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", default="", help="limit to one workspace")
    parser.add_argument(
        "--output",
        default=str(ROOT / "artifacts" / "audit-chain-head.json"),
    )
    args = parser.parse_args(argv)
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip().lstrip("\ufeff")
    commit = _git("rev-parse", "HEAD")
    with core_connection() as conn:
        if args.workspace:
            workspaces = [args.workspace]
        else:
            rows = conn.execute(
                "SELECT DISTINCT workspace_id FROM public.audit_events ORDER BY workspace_id"
            ).fetchall()
            workspaces = [str(row["workspace_id"]) for row in rows]
        results = [verify_workspace(conn, workspace) for workspace in workspaces]
    anchor = build_anchor(results, version=version, commit=commit)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(anchor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": anchor["ok"],
        "output": str(output),
        "workspaces": len(anchor["workspaces"]),
        "manifest_sha256": anchor["manifest_sha256"],
    }, ensure_ascii=False))
    return 0 if anchor["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
