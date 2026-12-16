"""scipal-artifact MCP server: thin forwarding to artifact API.

Read tools are open to DSH; scope/promote writes remain human-gated by the
HTTP API and the DSH bundle policy.
"""
from __future__ import annotations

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
    "scipal-artifact",
    version="0.1.0",
    instructions=(
        "Artifact manifest queries; scope/promote writes require human action. "
        "Payload download stays on the HTTP API so binary content is not "
        "smuggled through MCP text."
    ),
)


@mcp.tool(description="List artifact manifests (GET /api/artifacts).")
def artifact_list(owner: str = "", state: str = "", limit: int = 50) -> str:
    query = f"?owner={owner}&state={state}&limit={max(1, min(limit, 500))}"
    return _call("GET", "/api/artifacts" + query)


@mcp.tool(description="Get one artifact manifest (GET /api/artifacts/<id>).")
def artifact_get(artifact_id: str) -> str:
    return _call("GET", f"/api/artifacts/{_path_segment(artifact_id)}")


@mcp.tool(description="Get publication/citation gate for a formal artifact.")
def artifact_export(artifact_id: str) -> str:
    return _call("GET", f"/api/artifacts/{_path_segment(artifact_id)}/export")


@mcp.tool(description="Set artifact scope to working or formal (explicit declaration). Human-gated; DSH agent calls are rejected.")
def artifact_set_scope(artifact_id: str, scope: str, actor: str = "human") -> str:
    return _call("POST", f"/api/artifacts/{_path_segment(artifact_id)}/scope", {"scope": scope, "actor": actor})


@mcp.tool(description="Promote a draft artifact, optionally linking source claim IDs. Human-gated; DSH agent calls are rejected.")
def artifact_promote(artifact_id: str, storage_mode: str = "classified", source_claim_ids: str = "", actor: str = "human") -> str:
    import json

    claims = [item.strip() for item in source_claim_ids.split(",") if item.strip()]
    return _call(
        "POST",
        f"/api/artifacts/{_path_segment(artifact_id)}/promote",
        {"storage_mode": storage_mode, "source_claim_ids": claims, "actor": actor},
    )


if __name__ == "__main__":
    mcp.run()
