#!/usr/bin/env python3
"""Authenticated read-only HTTP smoke using a test session.

Requires the same SCIPAL_* DSN environment as the app. It does not create users
or write to the database.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api_server_factory import create_app  # noqa: E402


def main() -> int:
    app = create_app()
    client = app.test_client()
    user_id = os.environ.get("SCIPAL_SMOKE_USER", "local")
    workspace_id = os.environ.get("SCIPAL_SMOKE_WORKSPACE", "ws_default")
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["workspace_id"] = workspace_id

    paths = [
        "/api/claims",
        "/api/claims/claim_hcc_triple_os",
        "/api/claims/claim_hcc_triple_os/evidence-audit",
        "/api/claim-proposals",
        "/api/artifacts",
    ]
    results = []
    for path in paths:
        response = client.get(path)
        results.append({"path": path, "status": response.status_code, "bytes": len(response.data)})

    artifacts = (client.get("/api/artifacts").get_json() or {}).get("artifacts") or []
    if artifacts:
        artifact_id = artifacts[0]["artifact_id"]
        for path in (
            f"/api/artifacts/{artifact_id}",
            f"/api/artifacts/{artifact_id}/projection",
            f"/api/artifacts/{artifact_id}/events",
        ):
            response = client.get(path)
            results.append({"path": path, "status": response.status_code, "bytes": len(response.data)})

    ok = all(item["status"] == 200 for item in results)
    print(json.dumps({"ok": ok, "user": user_id, "workspace": workspace_id, "results": results}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
