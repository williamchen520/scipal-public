#!/usr/bin/env python3
"""Generate the top-level codemap for DSH NEXT.

The codemap is a projection, not a source of truth. It is validated against
paths and current counters; `--check` fails when it is stale.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "codemap.md"
ARCH = ROOT / "ARCHITECTURE.json"
CAPS = ROOT / "docs" / "capabilities" / "manifest.yaml"

LANES = [
    ("human", "Human", "H1–H5 判断、审批、仲裁、发布、合并", ["frontend/", "routes/"]),
    ("orchestration", "Orchestration", "DSH/MCP 编排，不裁决内容", ["mcp_server/", "packages/dsh-scipal/"]),
    ("domain", "Domain", "科研领域、证据、仲裁、Harness、Agent 契约", ["services/", "agent_plugins/bio/"]),
    ("data", "Data", "物理 schema 与迁移", ["deploy/sql/"]),
    ("execution", "Execution", "任务、worker、sandbox、watch、失败/HITL", ["services/watch/", "services/unified_task_manager.py", "scripts/run_watch_due.py"]),
]

MODULES = [
    ("human", "frontend/", "Human", "Web 工作台与人工操作入口", ["routes/"], ["写其他领域表"], []),
    ("orchestration", "mcp_server/", "Orchestration", "MCP stdio servers；harness 8 tools/4 resources", ["services/"], ["裁决 claim/证据/发布"], []),
    ("orchestration", "packages/dsh-scipal/", "Orchestration", "DSH profile/bridge contract", [], ["直接写 SciPal 表"], []),
    ("domain", "services/search/", "Search", "混合检索、RRF、rerank", ["services/db/", "services/evidence/"], ["claims 写路径"], []),
    ("domain", "services/evidence/", "Evidence", "EvidenceRef、anchor、reanchor", ["services/db/"], ["arbitration 物理表"], ["claims"]),
    ("domain", "services/claims/", "Claims", "claim card、evidence、formal gate", ["services/arbitration/", "services/db/"], ["publication 物理表"], ["claims"]),
    ("domain", "services/review/", "Review", "综述、outline、export", ["services/claims/", "services/db/"], ["arbitration 写路径"], []),
    ("domain", "services/artifacts/", "Publication", "artifact manifest、rendition、publication", ["services/claims/snapshot", "services/db/"], ["claims 物理表"], ["publication"]),
    ("domain", "services/arbitration/", "Arbitration", "独立仲裁 case/decision/feedback", ["services/db/", "services/evidence/ref"], ["services/claims", "services/review", "services/agents"], ["arbitration"]),
    ("domain", "services/harness/", "Harness", "trial、snapshot、assertion、runner、trace", ["services/db/", "services/agents/"], ["claims/publication/arbitration 物理表"], ["harness"]),
    ("domain", "services/agents/", "Agents", "AgentManifest/Result、registry、intake、feedback", ["services/arbitration/contracts", "services/evidence/ref"], ["arbitration.cases/events 直写"], []),
    ("domain", "agent_plugins/bio/", "BioPlugin", "插件层，只读消费者，只产出 BioArtifact；无核心状态写入权限", ["agent_plugins._sdk"], ["services.*", "routes.*", "mcp_server.*", "db.*", "raw SQL", "claim/arbitration state writes"], []),
    ("domain", "agent_plugins/_sdk/", "BioSDK", "bio 契约与 bridge；唯一允许 bio import 的入口", [], ["core services", "raw SQL", "claim/arbitration state writes"], []),
    ("data", "deploy/sql/", "Data", "migrations 与 schema ownership", [], ["跨 schema 未授权写"], ["claims", "publication", "arbitration", "harness", "public", "auth"]),
    ("execution", "services/watch/", "Execution", "watch profiles / due runs", ["services/db/"], ["claims 物理表"], []),
    ("execution", "services/unified_task_manager.py", "Execution", "task 状态机 / lease", ["services/db/"], ["claims 写路径"], []),
]

FORBIDDEN = [
    ("services/arbitration", "services/claims", "仲裁不依赖 claim 实现"),
    ("services/arbitration", "services/review", "仲裁不依赖 review"),
    ("services/arbitration", "services/agents", "仲裁不依赖 Agent"),
    ("services/harness", "claims.claim_cards", "Harness 不写 Claims"),
    ("services/harness", "publication.artifact_manifest", "Harness 不写 Publication"),
    ("services/harness", "arbitration.cases", "Harness 不写 Arbitration"),
    ("services/agents", "arbitration.cases", "Agent 不直接写仲裁"),
    ("agent_plugins/bio", "services.* / routes.* / mcp_server.*", "插件只读 SDK，禁止向上渗透"),
    ("agent_plugins/bio", "claims / arbitration tables", "插件无核心状态写入权限"),
    ("routes/", "direct complex SQL", "route 调 service/projection"),
    ("DSH", "adjudication / direct writes", "DSH 只编排，不裁决"),
]


def _endpoint_count() -> int:
    data = json.loads(ARCH.read_text(encoding="utf-8"))
    return len(data.get("api", {}).get("endpoints", []))


def _migration_count() -> int:
    lock = json.loads((ROOT / "deploy" / "migrations.lock.json").read_text(encoding="utf-8"))
    return len(lock.get("migrations", []))


def _capability_count() -> int:
    return len((yaml.safe_load(CAPS.read_text(encoding="utf-8")) or {}).get("capabilities") or [])


def _harness_counts() -> tuple[int, int]:
    text = (ROOT / "mcp_server" / "harness_server.py").read_text(encoding="utf-8")
    return len(re.findall(r"@mcp\.tool", text)), len(re.findall(r"@mcp\.resource", text))


def render() -> str:
    endpoints = _endpoint_count()
    migrations = _migration_count()
    caps = _capability_count()
    tools, resources = _harness_counts()
    lines = [
        "<!-- generated by scripts/export_codemap.py; do not edit by hand -->",
        "",
        "# SciPal Codemap",
        "",
        "> Projection for DSH NEXT. Source of truth: `ARCHITECTURE.json`, `docs/capabilities/manifest.yaml`, `deploy/sql/`, module paths.",
        "> Regenerate: `python scripts/export_codemap.py --write`; check: `--check`.",
        "",
        "## Current counters",
        "",
        "```text",
        f"endpoint definitions: {endpoints}",
        f"migrations: {migrations}",
        f"capabilities: {caps}",
        f"harness tools: {tools}",
        f"harness resources: {resources}",
        "```",
        "",
        "## Five lanes",
        "",
        "| Lane | Responsibility | Code surfaces |",
        "|---|---|---|",
    ]
    for lane_id, title, responsibility, surfaces in LANES:
        lines.append(f"| `{lane_id}` / {title} | {responsibility} | {', '.join(f'`{s}`' for s in surfaces)} |")
    lines += [
        "",
        "## Modules",
        "",
        "| Lane | Path | Owner | Responsibility | Allowed | Forbidden | Schemas |",
        "|---|---|---|---|---|---|---|",
    ]
    for lane, path, owner, responsibility, allowed, forbidden, schemas in MODULES:
        lines.append(
            "| `%s` | `%s` | %s | %s | %s | %s | %s |"
            % (
                lane,
                path,
                owner,
                responsibility,
                ", ".join(f"`{x}`" for x in allowed) or "-",
                ", ".join(f"`{x}`" for x in forbidden) or "-",
                ", ".join(f"`{x}`" for x in schemas) or "-",
            )
        )
    lines += [
        "",
        "## Forbidden dependencies",
        "",
        "| From | To | Reason |",
        "|---|---|---|",
    ]
    for source, target, reason in FORBIDDEN:
        lines.append(f"| `{source}` | `{target}` | {reason} |")
    lines += [
        "",
        "## Hard boundaries",
        "",
        "```text",
        "Human: H1–H5, approval, arbitration, publication, merge",
        "Orchestration: DSH/MCP calls; never adjudicates content",
        "Domain: arbitration independent; Harness is not the production runtime",
        "Data: each schema has one owner; no cross-owner physical writes",
        "Execution: failure -> retry/backoff -> failed -> waiting_human",
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render()
    if args.write:
        OUT.write_text(expected, encoding="utf-8", newline="\n")
        print(f"wrote {OUT.relative_to(ROOT)}")
        return 0
    if args.check:
        if not OUT.exists():
            print(f"codemap missing: {OUT.relative_to(ROOT)}")
            return 1
        actual = OUT.read_text(encoding="utf-8")
        if actual != expected:
            print("codemap stale; run python scripts/export_codemap.py --write")
            return 1
        print("codemap OK")
        return 0
    print(expected)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
