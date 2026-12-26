#!/usr/bin/env python3
"""DSH-side Harness regression through real MCP stdio.

Flow:
  seed reference trial (fixture setup, not MCP)
  -> harness_list_trials
  -> harness_submit_trial
  -> reference agent actual
  -> harness_evaluate_run
  -> harness_get_trace
  -> harness_replay_run
  -> compare resource

Requires SCIPAL_* DSN environment. The fixture seed is setup, not a DSH call.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

from services.agents.builtin_agents import ReferenceClusteringAgent  # noqa: E402
from services.harness.contracts import TrialSpec  # noqa: E402
from services.harness.service import TrialService  # noqa: E402

TRIAL_ID = "trial_reference_clustering"


def seed() -> None:
    service = TrialService()
    if service.store.get_trial(TRIAL_ID):
        return
    service.create_trial(
        TrialSpec(
            trial_id=TRIAL_ID,
            name="reference clustering regression",
            agent_ref="reference_clustering",
            assertions=(
                {"name": "clusters", "kind": "range", "path": "clusters", "min": 5},
            ),
        )
    )


def _payload(result) -> dict:
    if getattr(result, "is_error", False):
        raise RuntimeError(f"MCP tool error: {result}")
    text = result.content[0].text if result.content else "{}"
    return json.loads(text)


async def regression() -> dict:
    seed()
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "mcp_server" / "harness_server.py")],
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    agent = ReferenceClusteringAgent()
    first = agent.execute({"run_id": "run_dsh_1", "resolution": 0.8})
    second = agent.execute({"run_id": "run_dsh_2", "resolution": 1.0})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            if len(names) > 8:
                raise RuntimeError(f"too many harness tools: {len(names)}")
            issued = _payload(await session.call_tool("harness_submit_trial", {"trial_id": TRIAL_ID}))
            run_id = issued["run_id"]
            evaluated = _payload(await session.call_tool("harness_evaluate_run", {"run_id": run_id, "actual": first.actual}))
            trace = _payload(await session.call_tool("harness_get_trace", {"run_id": run_id}))
            replayed = _payload(await session.call_tool("harness_replay_run", {"run_id": run_id, "actual": second.actual}))
            compare = await session.read_resource(f"harness://runs/{run_id}/compare/{replayed['run_id']}")
            compared = json.loads(compare.contents[0].text)
    return {
        "tools": sorted(names),
        "run_id": run_id,
        "first_status": evaluated["status"],
        "first_passed": [item["passed"] for item in evaluated["assertions"]],
        "trace_events": len(trace),
        "replay_run_id": replayed["run_id"],
        "replay_status": replayed["status"],
        "changed_assertions": compared["changed_assertions"],
        "trial_id": TRIAL_ID,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = asyncio.run(regression())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
