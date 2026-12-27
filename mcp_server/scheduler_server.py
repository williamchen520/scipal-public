"""scipal-scheduler MCP server: thin forwarding to agent task API.

serverName: scipal-scheduler
transport: stdio

Hard rules:
  - no SciPal internal imports
  - only existing HTTP routes
  - stdout is JSON-RPC; never print to stdout
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcp.server.mcpserver import MCPServer  # noqa: E402

from _env import load_api_env_file  # noqa: E402
from _forward import _call, _path_segment  # noqa: E402


load_api_env_file()

SERVER_NAME = "scipal-scheduler"
SERVER_VERSION = "0.1.0"

mcp = MCPServer(
    SERVER_NAME,
    version=SERVER_VERSION,
    instructions=(
        "SciPal durable agent task and external execution tools. "
        "Create/query/cancel/decide tasks and submit execution-api/v1 requests. "
        "No worker or scheduler runs inside this MCP server."
    ),
)


def _parse_input(raw: str) -> dict:
    if not raw.strip():
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("input_json must be a JSON object")
    return value


@mcp.tool(description="Create a durable agent task (POST /api/agent-tasks).")
def task_create(
    mode: str,
    type: str,
    input_json: str = "{}",
    idempotency_key: str = "",
    priority: str = "",
    project_id: str = "",
) -> str:
    try:
        payload = {
            "mode": mode,
            "type": type,
            "input": _parse_input(input_json),
        }
    except (ValueError, json.JSONDecodeError) as exc:
        return json.dumps({"ok": False, "status": 400, "error": str(exc)}, ensure_ascii=False)
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key
    if priority:
        payload["priority"] = priority
    if project_id:
        payload["project_id"] = project_id
    return _call("POST", "/api/agent-tasks", payload)


@mcp.tool(description="Submit an execution-api/v1 request (POST /api/bio/runs).")
def execution_submit(request_json: str) -> str:
    try:
        payload = _parse_input(request_json)
    except (ValueError, json.JSONDecodeError) as exc:
        return json.dumps({"ok": False, "status": 400, "error": str(exc)}, ensure_ascii=False)
    if not str(payload.get("api_version") or "").strip():
        return json.dumps(
            {"ok": False, "status": 400, "error": "api_version is required"},
            ensure_ascii=False,
        )
    return _call("POST", "/api/bio/runs", payload)


@mcp.tool(description="Get a durable agent task (GET /api/agent-tasks/<id>).")
def task_get(task_id: str) -> str:
    return _call("GET", f"/api/agent-tasks/{_path_segment(task_id)}")


@mcp.tool(description="Cancel a queued or waiting task (POST /api/agent-tasks/<id>/cancel).")
def task_cancel(task_id: str) -> str:
    return _call("POST", f"/api/agent-tasks/{_path_segment(task_id)}/cancel", {})


@mcp.tool(description="Human decision on a waiting task (POST /api/agent-tasks/<id>/decision). Requires human action; DSH agent calls are rejected without the human-action header.")
def task_decide(
    task_id: str,
    decision: str,
    actor: str = "human",
    reason: str = "",
) -> str:
    return _call(
        "POST",
        f"/api/agent-tasks/{_path_segment(task_id)}/decision",
        {"decision": decision, "actor": actor, "reason": reason},
    )


if __name__ == "__main__":
    mcp.run()
