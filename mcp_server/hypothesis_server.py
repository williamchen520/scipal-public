"""scipal-hypothesis MCP server: thin forwarding to hypothesis API.

serverName: scipal-hypothesis
transport: stdio

Hard rules:
  - no SciPal internal imports
  - only HTTP routes
  - stdout is JSON-RPC; never print to stdout
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.mcpserver import MCPServer  # noqa: E402

from _forward import _call, _path_segment  # noqa: E402


def _load_env_file() -> None:
    path = os.environ.get("SCIPAL_API_ENV_FILE", "")
    if not path or not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_env_file()

mcp = MCPServer(
    "scipal-hypothesis",
    version="0.1.0",
    instructions=(
        "Single-user hypothesis workbench. Collect candidates, review them, "
        "and only promote with explicit human claim text. No automatic judgment."
    ),
)


@mcp.tool(description="Create a hypothesis (POST /api/hypotheses).")
def hypothesis_create(
    title: str,
    statement: str,
    rationale: str = "",
    owner_id: str = "local",
) -> str:
    return _call(
        "POST",
        "/api/hypotheses",
        {"title": title, "statement": statement, "rationale": rationale, "owner_id": owner_id},
    )


@mcp.tool(description="List hypotheses (GET /api/hypotheses).")
def hypothesis_list(limit: int = 50) -> str:
    return _call("GET", f"/api/hypotheses?limit={max(1, min(limit, 200))}")


@mcp.tool(description="Get one hypothesis with versions/claims/assessments.")
def hypothesis_get(hypothesis_id: str) -> str:
    return _call("GET", f"/api/hypotheses/{_path_segment(hypothesis_id)}")


@mcp.tool(description="Run a hypothesis action (POST /api/hypotheses/<id>/actions). assess/review/reopen/promote require human action; DSH agent calls are rejected.")
def hypothesis_action(hypothesis_id: str, action: str, payload_json: str = "{}") -> str:
    try:
        payload = json.loads(payload_json) if payload_json.strip() else {}
    except json.JSONDecodeError as exc:
        return json.dumps({"ok": False, "status": 400, "error": str(exc)}, ensure_ascii=False)
    if not isinstance(payload, dict):
        return json.dumps({"ok": False, "status": 400, "error": "payload_json must be an object"}, ensure_ascii=False)
    payload["action"] = action
    return _call("POST", f"/api/hypotheses/{_path_segment(hypothesis_id)}/actions", payload)


@mcp.tool(description="List candidates for a hypothesis (GET .../candidates).")
def hypothesis_candidates(hypothesis_id: str, status: str = "") -> str:
    suffix = f"?status={status}" if status else ""
    return _call("GET", f"/api/hypotheses/{_path_segment(hypothesis_id)}/candidates{suffix}")


@mcp.tool(description="Mechanism/status coverage for a hypothesis (GET .../coverage).")
def hypothesis_coverage(hypothesis_id: str) -> str:
    return _call("GET", f"/api/hypotheses/{_path_segment(hypothesis_id)}/coverage")


@mcp.tool(description="Read-only claim evidence aggregation for a hypothesis (GET .../evidence).")
def hypothesis_evidence(hypothesis_id: str) -> str:
    return _call("GET", f"/api/hypotheses/{_path_segment(hypothesis_id)}/evidence")


if __name__ == "__main__":
    mcp.run()
