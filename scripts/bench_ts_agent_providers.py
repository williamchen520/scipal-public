#!/usr/bin/env python3
"""Run the TS Agent provider evaluation on golden code tasks.

Examples:
  python scripts/bench_ts_agent_providers.py --provider local_model
  python scripts/bench_ts_agent_providers.py --provider dsh --provider ts_agent

Provider commands come from SCIPAL_DSH_ACP_COMMAND / SCIPAL_TS_AGENT_COMMAND.
The local_model path uses the existing SciPal LLM client configuration.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from code_rag.code_intelligence import CodeIntelligence
from services.agents.bio_code import build_code_authoring_provider
from services.agents.ts_agent_eval import load_golden_tasks, run_provider_benchmark

DEFAULT_TASKS = ROOT / "eval" / "code_rag_tasks.jsonl"


def search_from_intelligence(tools: CodeIntelligence, query: str, top_k: int) -> list[dict[str, Any]]:
    limit = max(1, min(int(top_k), 20))
    hits = tools.symbol_search(query, limit=limit)["hits"]
    if not hits:
        for token in sorted({part for part in str(query).split() if len(part) > 1})[:8]:
            hits.extend(tools.symbol_search(token, limit=limit)["hits"])
    names = list(dict.fromkeys(item["node"]["name"] for item in hits))
    if not names:
        return []
    bundle = tools.compose_context(names, budget_tokens=800, max_chars=3000)
    result = []
    for item in bundle["evidence"]:
        node = item["node"]
        result.append({
            "unit_id": node["node_id"], "symbol_name": node["name"],
            "path": node["path"], "start_line": node["start_line"],
            "end_line": node["end_line"], "snippet": item["snippet"]["text"],
            "ref": tools.profile.commit,
            "package_version": tools.profile.version,
        })
    return result[:limit]


def _local_completion(system_prompt: str, user_prompt: str) -> str:
    from services.review.llm_client import create_llm_client

    return create_llm_client(data_class="public").chat(
        system_prompt,
        user_prompt,
        license_value="public",
        source="public",
        confirmed=True,
    )


def _sandbox_test_runner(proposal: Any, task: dict[str, Any]) -> dict[str, Any]:
    from scripts.code_sandbox import run_sandbox

    repo = Path(str(task.get("repo") or "eval/fixtures/tiny_py_repo"))
    if not repo.is_absolute():
        repo = ROOT / repo
    files: dict[str, str] = {}
    if repo.is_dir():
        for path in repo.rglob("*"):
            if path.is_file():
                files[path.relative_to(repo).as_posix()] = path.read_text(encoding="utf-8-sig")
    for item in getattr(proposal, "files", ()) or ():
        files[str(item.get("path") or "")] = str(item.get("content") or "")
    files = {path: content for path, content in files.items() if path}
    if not files:
        return {"status": "skipped"}
    with tempfile.TemporaryDirectory(prefix="scipal-ts-eval-") as tmp:
        proposal_path = Path(tmp) / "proposal.json"
        proposal_path.write_text(
            json.dumps({"files": [
                {"path": path, "content": content}
                for path, content in sorted(files.items())
            ]}, ensure_ascii=False),
            encoding="utf-8",
        )
        result = run_sandbox(
            proposal_path,
            image="scipal-app:latest",
            test_module=str(task.get("test_module") or "test_mathmod"),
            timeout=60,
        )
    return {
        "status": str(result.get("status") or "failed"),
        "exit_code": result.get("exit_code"),
        "duration_seconds": result.get("duration_seconds"),
        "stdout": str(result.get("stdout") or ""),
        "stderr": str(result.get("stderr") or ""),
    }


def build_providers(
    providers: list[str],
    search: Any,
    *,
    dsh_command: list[str] | None = None,
    ts_agent_command: list[str] | None = None,
) -> dict[str, Any]:
    selected: dict[str, Any] = {}
    for name in providers:
        if name == "local_model":
            selected[name] = build_code_authoring_provider(
                search, _local_completion, provider="local_model",
            )
        elif name == "dsh":
            if not (dsh_command or os.environ.get("SCIPAL_DSH_ACP_COMMAND")):
                continue
            selected[name] = build_code_authoring_provider(
                search, provider="dsh", dsh_command=dsh_command,
            )
        elif name in {"ts_agent", "tsagent", "pi"}:
            if not (ts_agent_command or os.environ.get("SCIPAL_TS_AGENT_COMMAND")):
                continue
            selected["ts_agent"] = build_code_authoring_provider(
                search, provider="ts_agent", ts_agent_command=ts_agent_command,
            )
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default=str(DEFAULT_TASKS))
    parser.add_argument("--repo", default="", help="package/repo root for CodeIntelligence")
    parser.add_argument("--provider", action="append", default=[],
                        choices=("local_model", "dsh", "ts_agent", "tsagent", "pi"))
    parser.add_argument("--dsh-command", default="")
    parser.add_argument("--ts-agent-command", default="")
    parser.add_argument("--allow-cloud", action="store_true",
                        help="allow the configured cloud model for the public fixture")
    parser.add_argument("--execute", action="store_true",
                        help="run generated proposals in the SciPal Docker sandbox")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    if args.allow_cloud:
        os.environ["SCIPAL_MODEL_GATEWAY_LOCAL_ONLY"] = "0"
    tasks = load_golden_tasks(args.tasks)
    repo = args.repo or str(ROOT / str(tasks[0].get("repo") or "eval/fixtures/tiny_py_repo"))
    tools = CodeIntelligence(Path(repo), snapshot_id="ts-agent-eval", commit="ts-agent-eval")
    search = lambda query, top_k: search_from_intelligence(tools, query, top_k)
    providers = build_providers(
        args.provider or ["local_model", "dsh", "ts_agent"],
        search,
        dsh_command=shlex.split(args.dsh_command) if args.dsh_command else None,
        ts_agent_command=shlex.split(args.ts_agent_command) if args.ts_agent_command else None,
    )
    if not providers:
        print("no providers configured", file=sys.stderr)
        return 2
    report = run_provider_benchmark(
        providers, tasks,
        test_runner=_sandbox_test_runner if args.execute else None,
    )
    report["repo"] = str(repo)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
