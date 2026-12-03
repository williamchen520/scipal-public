#!/usr/bin/env python3
"""W1.1 cross-schema write audit.

This is an audit scanner, not a fixer. It reads Python source, extracts SQL
write statements from string constants and reports writes whose target schema
is not owned by the source module.

Exit code is 0 by default so the P1 report can be generated without changing
the build; `--fail` turns findings into a blocking check for a future baseline.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "docs/architecture/cross-schema-write-baseline.json"
SCAN_ROOTS = ("services", "routes", "mcp_server", "agent_plugins")
CORE_SCHEMAS = {"claims", "publication", "arbitration", "harness", "public"}
SCHEMA_FOR_PATH = {
    "services/claims": "claims",
    "services/artifacts": "publication",
    "services/arbitration": "arbitration",
    "services/harness": "harness",
    "services/governance": "public",
}
TABLE_SCHEMA = {
    "claim_cards": "claims",
    "claim_card_evidence": "claims",
    "claim_card_events": "claims",
    "artifact_manifest": "publication",
    "artifact_revisions": "publication",
    "artifact_manifest_events": "publication",
    "viewpoint_entries": "publication",
    "viewpoint_index": "publication",
    "viewpoint_outbox": "publication",
    "cases": "arbitration",
    "positions": "arbitration",
    "events": "arbitration",
    "trials": "harness",
    "snapshots": "harness",
    "runs": "harness",
    "assertions": "harness",
    "trace_events": "harness",
    "audit_events": "public",
    "evidence_rows": "public",
    "rag_evidence": "public",
}
DOMAIN_TABLES = {
    "review": {"evidence_rows"},
    "rag_control": {"rag_evidence"},
    "observability": {"trace_events"},
}
WRITE_RE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO)\s+([A-Za-z_][\w.]*)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    source_domain: str
    table: str
    target_schema: str
    kind: str
    snippet: str


def source_domain(rel: str) -> str:
    if rel.startswith("routes/"):
        return "route"
    for prefix, domain in SCHEMA_FOR_PATH.items():
        if rel == prefix or rel.startswith(prefix + "/"):
            return domain
    if rel.startswith("services/db/"):
        return "platform"
    if rel.startswith("services/agents/"):
        return "agents"
    if rel.startswith("services/"):
        return rel.split("/", 2)[1]
    return ""


def _target_schema(table: str) -> tuple[str, str]:
    if "." in table:
        schema, name = table.split(".", 1)
        return schema.lower(), name.lower()
    return "", table.lower()


def scan_file(path: Path, root: Path) -> list[Finding]:
    rel = path.relative_to(root).as_posix()
    domain = source_domain(rel)
    if not domain:
        return []
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except SyntaxError:
        return []
    out: list[Finding] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        text = node.value
        for match in WRITE_RE.finditer(text):
            table = match.group(1)
            schema, name = _target_schema(table)
            target = schema or TABLE_SCHEMA.get(name, "")
            if target not in CORE_SCHEMAS:
                continue
            if name in DOMAIN_TABLES.get(domain, set()):
                continue
            if domain == "route":
                kind = "route_write"
            elif domain == "platform" and target == "public":
                continue
            elif domain == "agents":
                kind = "agent_write"
            elif domain != target:
                kind = "cross_domain_write"
            elif not schema:
                kind = "unqualified_same_domain"
            else:
                continue
            out.append(
                Finding(
                    path=rel,
                    line=getattr(node, "lineno", 0),
                    source_domain=domain,
                    table=table,
                    target_schema=target,
                    kind=kind,
                    snippet=text.strip().splitlines()[0][:180],
                )
            )
    return out


def scan_tree(root: Path = ROOT) -> list[Finding]:
    findings: list[Finding] = []
    for base in SCAN_ROOTS:
        for path in sorted((root / base).rglob("*.py")):
            findings.extend(scan_file(path, root))
    return findings


def _counts(findings: list[Finding]) -> Counter[tuple[str, str, str]]:
    return Counter((item.path, item.table, item.kind) for item in findings)


def _load_baseline() -> dict[str, int]:
    if not BASELINE.exists():
        return {}
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    return {key: int(value) for key, value in data.get("counts", {}).items()}


def _write_baseline(findings: list[Finding]) -> int:
    data = {
        "note": "R4 baseline; each entry must name a service/port fix or an explicit exemption.",
        "counts": {"::".join(key): count for key, count in sorted(_counts(findings).items())},
    }
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return sum(data["counts"].values())


def _new_findings(findings: list[Finding]) -> list[str]:
    baseline = _load_baseline()
    return [
        f"{'::'.join(key)} {count} > baseline {baseline.get('::'.join(key), 0)}"
        for key, count in sorted(_counts(findings).items())
        if count > baseline.get("::".join(key), 0)
    ]


def render_markdown(findings: list[Finding]) -> str:
    lines = [
        "# W1.1 跨 schema 写入扫描报告",
        "",
        "> 自动生成：`scripts/cross_schema_write_guard.py`",
        "> 范围：`services/` `routes/` `mcp_server/` `agent_plugins/`",
        "> 不扫：tests/scripts/deploy/sql/build_db",
        "",
        "## 汇总",
        "",
        "```text",
        f"findings: {len(findings)}",
        f"cross-domain/route: {sum(1 for x in findings if x.kind in {'cross_domain_write', 'route_write', 'agent_write'})}",
        f"same-domain unqualified: {sum(1 for x in findings if x.kind == 'unqualified_same_domain')}",
        "```",
        "",
    ]
    if not findings:
        lines += ["未发现跨域写入。", ""]
        return "\n".join(lines)
    lines += [
        "| 文件 | 行 | 来源域 | 目标 | 类型 | 片段 |",
        "|---|---|---|---|---|---|",
    ]
    for item in findings:
        lines.append(
            f"| `{item.path}` | {item.line} | {item.source_domain} | `{item.table}` | {item.kind} | `{item.snippet}` |"
        )
    lines += [
        "",
        "## 处置",
        "",
        "```text",
        "本报告只审计，不修代码。",
        "跨域写入必须改为 service/port，或逐条登记豁免。",
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write", default="")
    parser.add_argument("--fail", action="store_true")
    parser.add_argument("--write-baseline", action="store_true")
    args = parser.parse_args()
    findings = scan_tree()
    if args.write_baseline:
        print(f"wrote cross-schema baseline entries={_write_baseline(findings)}")
        return 0
    if args.write:
        Path(args.write).write_text(render_markdown(findings), encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps([asdict(item) for item in findings], ensure_ascii=False, indent=2))
    elif not args.write:
        for item in findings:
            print(f"{item.path}:{item.line}: {item.kind} -> {item.table}")
    print(f"cross-schema findings={len(findings)}")
    if args.fail:
        new = _new_findings(findings)
        for item in new:
            print(item)
        return 1 if new else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
