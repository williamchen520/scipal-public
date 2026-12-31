"""SciPal Harness MCP gateway (H2).

Thin stdio server. Exposes only the Harness control plane; it does not expose
claims, arbitration, RAG, or workflow tools. Run with SCIPAL_* DSN env.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp.server.mcpserver import MCPServer  # noqa: E402

from mcp_server._env import load_harness_env_file  # noqa: E402

from services.harness.contracts import TrialRun, TrialSpec  # noqa: E402
from services.harness.service import TrialService  # noqa: E402

load_harness_env_file()

SERVER_NAME = "scipal-harness"
SERVER_VERSION = "0.1.0"

mcp = MCPServer(
    SERVER_NAME,
    version=SERVER_VERSION,
    instructions=(
        "SciPal Harness 控制面：提交试验、查询运行、读取 trace、执行 H1 断言评估。"
        "不暴露 claim/仲裁/RAG 工具；长任务由 DSH 轮询 run_id。"
    ),
)


def _run_dict(run: TrialRun) -> dict[str, Any]:
    return {
        "run_id": run.run_id,
        "trial_id": run.trial_id,
        "status": run.status,
        "snapshot_id": run.snapshot_id,
        "result": run.result,
        "error": run.error,
        "assertions": [
            {
                "name": item.name,
                "kind": item.kind,
                "passed": item.passed,
                "expected": item.expected,
                "actual": item.actual,
                "reason": item.reason,
            }
            for item in run.assertions
        ],
    }


def _trial_dict(spec: TrialSpec) -> dict[str, Any]:
    return {
        "trial_id": spec.trial_id,
        "name": spec.name,
        "fixture_ref": spec.fixture_ref,
        "agent_ref": spec.agent_ref,
        "assertions": list(spec.assertions),
        "tool_policy": spec.tool_policy,
        "snapshot_policy": spec.snapshot_policy,
    }


def _safe(fn) -> str:
    try:
        return json.dumps(fn(), ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        return json.dumps({"ok": False, "error": type(exc).__name__, "message": str(exc)[:500]}, ensure_ascii=False)


@mcp.tool(name="harness_list_trials", description="列出已登记的 trial。")
def harness_list_trials() -> str:
    return _safe(lambda: [ _trial_dict(spec) for spec in TrialService().list_trials() ])


@mcp.tool(name="harness_get_trial", description="读取一个 trial 定义。")
def harness_get_trial(trial_id: str) -> str:
    def go():
        spec = TrialService().store.get_trial(trial_id)
        return _trial_dict(spec) if spec else {"ok": False, "error": "not_found"}
    return _safe(go)


@mcp.tool(name="harness_submit_trial", description="提交一次 trial run，立即返回 run_id；长任务由调用方轮询。")
def harness_submit_trial(trial_id: str, snapshot_id: str = "", idempotency_key: str = "") -> str:
    return _safe(lambda: _run_dict(TrialService().submit(trial_id, snapshot_id=snapshot_id, idempotency_key=idempotency_key)))


@mcp.tool(name="harness_get_run", description="查询 run 状态、结果和断言。")
def harness_get_run(run_id: str) -> str:
    def go():
        run = TrialService().get_run(run_id)
        return _run_dict(run) if run else {"ok": False, "error": "not_found"}
    return _safe(go)


@mcp.tool(name="harness_cancel_run", description="取消 queued/running run。")
def harness_cancel_run(run_id: str) -> str:
    def go():
        run = TrialService().cancel(run_id)
        return _run_dict(run) if run else {"ok": False, "error": "not_found"}
    return _safe(go)


@mcp.tool(
    name="harness_get_trace",
    description="读取 run 的 trace 事件；默认一页 200 条，可用 after_seq/limit 分页。",
)
def harness_get_trace(run_id: str, after_seq: int = 0, limit: int = 200) -> str:
    return _safe(lambda: TrialService().trace(run_id, after_seq=after_seq, limit=limit))


@mcp.tool(
    name="harness_evaluate_run",
    description="H1 本地断言评估：用给定 actual JSON 执行断言，不运行 agent；仅用于契约/回归调试。",
)
def harness_evaluate_run(run_id: str, actual: dict[str, Any]) -> str:
    return _safe(lambda: _run_dict(TrialService().execute(run_id, actual)))


@mcp.tool(
    name="harness_replay_run",
    description="基于同一 trial/snapshot 创建 replay run；actual 省略则留在 queued 交给 runner。",
)
def harness_replay_run(run_id: str, actual: dict[str, Any] | None = None) -> str:
    return _safe(lambda: _run_dict(TrialService().replay(run_id, actual)))


@mcp.resource("harness://trials/{trial_id}", name="harness_trial", description="Trial 定义 JSON。")
def trial_resource(trial_id: str) -> str:
    spec = TrialService().store.get_trial(trial_id)
    return json.dumps(_trial_dict(spec) if spec else {"ok": False, "error": "not_found"}, ensure_ascii=False, default=str)


@mcp.resource("harness://runs/{run_id}", name="harness_run", description="Run 结果 JSON。")
def run_resource(run_id: str) -> str:
    run = TrialService().get_run(run_id)
    return json.dumps(_run_dict(run) if run else {"ok": False, "error": "not_found"}, ensure_ascii=False, default=str)


@mcp.resource("harness://runs/{run_id}/trace", name="harness_trace", description="Run trace JSON。")
def trace_resource(run_id: str) -> str:
    return json.dumps(TrialService().trace(run_id), ensure_ascii=False, default=str)


@mcp.resource(
    "harness://runs/{run_id}/compare/{other_run_id}",
    name="harness_compare",
    description="Compare two runs (status + assertions).",
)
def compare_resource(run_id: str, other_run_id: str) -> str:
    return json.dumps(TrialService().compare(run_id, other_run_id), ensure_ascii=False, default=str)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
