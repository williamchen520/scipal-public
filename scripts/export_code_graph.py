#!/usr/bin/env python3
"""Generate static code graphs for SciPal.

Outputs:
- docs/architecture/generated/import-map.{json,md}
- docs/architecture/generated/route-flow.{json,md}

The route flow is deliberately conservative: it joins the executable route
manifest to blueprint source modules, direct service imports, and SQL table
literals. It is not a runtime call graph.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

try:
    from scripts.code_graph_bindings import build_bindings
except ImportError:  # direct script execution
    from code_graph_bindings import build_bindings

ROOT = Path(__file__).resolve().parents[1]
PY_ROOTS = ("routes", "services", "code_rag", "build_db")
OUT_DIR = ROOT / "docs" / "architecture" / "generated"
OUT_IMPORT_JSON = OUT_DIR / "import-map.json"
OUT_IMPORT_MD = OUT_DIR / "import-map.md"
OUT_FLOW_JSON = OUT_DIR / "route-flow.json"
OUT_FLOW_MD = OUT_DIR / "route-flow.md"
OUT_BINDING_JSON = OUT_DIR / "binding-map.json"
OUT_BINDING_MD = OUT_DIR / "binding-map.md"

TABLE_RE = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE|DELETE\s+FROM)\s+"
    r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)",
    re.IGNORECASE,
)
TABLE_STOP = {
    "select", "where", "values", "set", "on", "using", "as", "returning",
    "dual", "unnest", "generate_series", "jsonb_array_elements",
    "a", "an", "the", "extract", "coalesce", "count", "sum", "max", "min",
    "now", "date", "interval", "lateral", "only", "table", "values",
}


def schema_tables() -> set[str]:
    tables: set[str] = set()
    for sql_path in sorted((ROOT / "build_db").glob("*.sql")):
        text = sql_path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(
            r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+"
            r"(?:[\w]+\.)?[\"`]?([A-Za-z_][A-Za-z0-9_]*)[\"`]?",
            text,
            re.IGNORECASE,
        ):
            tables.add(match.group(1).lower())
    return tables


def module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def discover_modules() -> dict[str, Path]:
    """Discover tracked Python files only.

    Untracked files in a developer worktree must not change generated maps;
    CI only sees tracked files, so including them creates false staleness.
    """
    modules: dict[str, Path] = {}
    result = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", *PY_ROOTS],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode == 0:
        paths = [ROOT / line.strip() for line in result.stdout.splitlines() if line.strip().endswith(".py")]
    else:
        paths = []
        for root_name in PY_ROOTS:
            root = ROOT / root_name
            if root.exists():
                paths.extend(root.rglob("*.py"))
    for path in sorted(set(paths)):
        if "__pycache__" in path.parts or not path.exists():
            continue
        modules[module_name(path)] = path
    return modules


def package_of(module: str) -> str:
    return module.rsplit(".", 1)[0] if "." in module else module


def resolve_relative(module: str, level: int, imported: str | None) -> str | None:
    if level == 0:
        return imported
    base = package_of(module)
    for _ in range(max(0, level - 1)):
        base = package_of(base)
    if imported:
        return f"{base}.{imported}" if base else imported
    return base


def parse_module(name: str, path: Path, modules: set[str]) -> dict[str, Any]:
    source = path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        return {
            "module": name,
            "path": str(path.relative_to(ROOT)),
            "imports": [],
            "tables": [],
            "blueprints": {},
            "route_defs": [],
            "parse_error": str(exc),
        }

    imports: set[str] = set()
    tables: set[str] = set()
    blueprints: dict[str, str] = {}
    route_defs: list[dict[str, Any]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                candidate = alias.name
                while candidate and candidate not in modules and "." in candidate:
                    candidate = candidate.rsplit(".", 1)[0]
                if candidate in modules and candidate != name:
                    imports.add(candidate)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_relative(name, node.level, node.module)
            if not base:
                continue
            for alias in node.names:
                candidate = f"{base}.{alias.name}" if alias.name != "*" else base
                if candidate in modules and candidate != name:
                    imports.add(candidate)
                elif base in modules and base != name:
                    imports.add(base)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if not isinstance(target, ast.Name):
                    continue
                call = node.value
                if isinstance(call, ast.Call):
                    func = call.func
                    func_name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""
                    if func_name == "Blueprint" and call.args and isinstance(call.args[0], ast.Constant):
                        blueprints[target.id] = str(call.args[0].value)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for deco in node.decorator_list:
                if not isinstance(deco, ast.Call):
                    continue
                func = deco.func
                method = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
                if method not in {"route", "get", "post", "put", "delete", "patch"}:
                    continue
                if not deco.args or not isinstance(deco.args[0], ast.Constant):
                    continue
                rule = str(deco.args[0].value)
                methods = [method.upper()] if method != "route" else ["GET"]
                for kw in deco.keywords:
                    if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        methods = [str(elt.value).upper() for elt in kw.value.elts if isinstance(elt, ast.Constant)]
                bp = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else ""
                route_defs.append({"function": node.name, "blueprint_var": bp, "rule": rule, "methods": methods})

    imports.discard(name)
    # Only scan SQL-like string literals. Scanning the whole source would treat
    # `from __future__` / `from flask` as table names.
    sql_chunks = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if re.search(r"\b(?:SELECT|INSERT|UPDATE|DELETE|FROM|JOIN)\b", node.value, re.IGNORECASE):
                sql_chunks.append(node.value)
    for table in TABLE_RE.findall("\n".join(sql_chunks)):
        table = table.lower()
        if table and len(table) > 1 and table not in TABLE_STOP and not table.startswith("__"):
            tables.add(table)

    return {
        "module": name,
        "path": str(path.relative_to(ROOT)),
        "imports": sorted(imports),
        "tables": sorted(tables),
        "blueprints": blueprints,
        "route_defs": route_defs,
        "parse_error": None,
    }


def find_cycles(nodes: list[str], edges: list[dict[str, str]]) -> list[list[str]]:
    graph: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        graph[edge["from"]].append(edge["to"])
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indexes: dict[str, int] = {}
    low: dict[str, int] = {}
    result: list[list[str]] = []

    def strongconnect(node: str) -> None:
        nonlocal index
        indexes[node] = low[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)
        for nxt in graph.get(node, []):
            if nxt not in indexes:
                strongconnect(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in on_stack:
                low[node] = min(low[node], indexes[nxt])
        if low[node] == indexes[node]:
            comp = []
            while True:
                item = stack.pop()
                on_stack.remove(item)
                comp.append(item)
                if item == node:
                    break
            if len(comp) > 1:
                result.append(sorted(comp))
    for node in nodes:
        if node not in indexes:
            strongconnect(node)
    return result


def build() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    modules = discover_modules()
    known_tables = schema_tables()
    parsed = [parse_module(name, path, set(modules)) for name, path in modules.items()]
    by_name = {item["module"]: item for item in parsed}

    edges: list[dict[str, str]] = []
    for item in parsed:
        for target in item["imports"]:
            edges.append({"from": item["module"], "to": target})
    edges = sorted({(e["from"], e["to"]) for e in edges})
    edge_rows = [{"from": a, "to": b} for a, b in edges]

    package_edges: set[tuple[str, str]] = set()
    for edge in edge_rows:
        a = edge["from"].split(".", 1)[0]
        b = edge["to"].split(".", 1)[0]
        if a != b:
            package_edges.add((a, b))

    source_hash = hashlib.sha256()
    for name, path in sorted(modules.items()):
        source_hash.update(name.encode())
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        source_hash.update(text.encode("utf-8"))
    source_sha = source_hash.hexdigest()

    import_model = {
        "_generated": {
            "do_not_edit": True,
            "generated_by": "scripts/export_code_graph.py",
            "source": "routes/services/code_rag/build_db",
            "source_sha256": source_sha,
        },
        "nodes": sorted(modules),
        "edges": edge_rows,
        "package_edges": [{"from": a, "to": b} for a, b in sorted(package_edges)],
        "cycles": find_cycles(sorted(modules), edge_rows),
        "stats": {
            "modules": len(modules),
            "internal_imports": len(edge_rows),
            "cycles": len(find_cycles(sorted(modules), edge_rows)),
            "parse_errors": sum(1 for item in parsed if item["parse_error"]),
        },
        "parse_errors": [
            {"module": item["module"], "error": item["parse_error"]}
            for item in parsed if item["parse_error"]
        ],
    }

    blueprint_to_module: dict[str, str] = {}
    for item in parsed:
        for bp_name in item["blueprints"].values():
            blueprint_to_module[bp_name] = item["module"]
    route_defs_by_module = {item["module"]: item["route_defs"] for item in parsed}

    routes_path = OUT_DIR / "routes.json"
    routes_data = json.loads(routes_path.read_text(encoding="utf-8")) if routes_path.exists() else {}
    routes = routes_data.get("routes", []) if isinstance(routes_data, dict) else routes_data
    flow_rows = []
    for route in routes:
        bp = route.get("blueprint", "")
        module = blueprint_to_module.get(bp)
        services = []
        tables: set[str] = set()
        if module:
            for target in by_name[module]["imports"]:
                if target.startswith("services."):
                    services.append(target)
                    tables.update(by_name.get(target, {}).get("tables", []))
            tables.update(by_name[module]["tables"])
        tables = {table.split(".")[-1] for table in tables if table.split(".")[-1] in known_tables}
        confidence = "route-only"
        if module and services and tables:
            confidence = "direct-import+sql-literal"
        elif module and services:
            confidence = "direct-import"
        flow_rows.append({
            "rule": route.get("rule"),
            "method": route.get("method"),
            "endpoint": route.get("endpoint"),
            "blueprint": bp,
            "source_module": module,
            "service_modules": sorted(set(services)),
            "tables": sorted(tables),
            "confidence": confidence,
        })

    flow_model = {
        "_generated": {
            "do_not_edit": True,
            "generated_by": "scripts/export_code_graph.py",
            "source": "docs/architecture/generated/routes.json + AST imports + SQL literals",
            "source_sha256": source_sha,
        },
        "routes": flow_rows,
        "stats": {
            "routes": len(flow_rows),
            "mapped_to_module": sum(1 for row in flow_rows if row["source_module"]),
            "with_service": sum(1 for row in flow_rows if row["service_modules"]),
            "with_table": sum(1 for row in flow_rows if row["tables"]),
            "by_confidence": dict(Counter(row["confidence"] for row in flow_rows)),
        },
        "limits": [
            "Static AST imports only; no runtime dispatch.",
            "Tables are SQL literals found in direct service modules, not query execution.",
            "Indirect service-to-service calls are not expanded.",
        ],
    }
    binding_model = build_bindings(modules)
    return import_model, flow_model, binding_model


def render_import_md(model: dict[str, Any]) -> str:
    lines = [
        "# Import Map",
        "",
        "> Generated by `scripts/export_code_graph.py --write`; do not edit.",
        "> Source: `routes/`, `services/`, `code_rag/`, `build_db/`.",
        "",
        "## Snapshot",
        "",
        "```text",
        f"modules:          {model['stats']['modules']}",
        f"internal imports: {model['stats']['internal_imports']}",
        f"cycles:           {model['stats']['cycles']}",
        f"parse errors:     {model['stats']['parse_errors']}",
        f"source SHA-256:   {model['_generated']['source_sha256']}",
        "```",
        "",
        "## Package graph",
        "",
        "```mermaid",
        "flowchart LR",
    ]
    for edge in model["package_edges"]:
        lines.append(f"  {edge['from']} --> {edge['to']}")
    lines += ["```", "", "## Largest module edges", "", "| from | to |", "|---|---|"]
    for edge in model["edges"][:60]:
        lines.append(f"| `{edge['from']}` | `{edge['to']}` |")
    if len(model["edges"]) > 60:
        lines.append(f"| … | {len(model['edges']) - 60} more |")
    lines += ["", "## Parse errors", ""]
    if model.get("parse_errors"):
        for item in model["parse_errors"]:
            lines.append(f"- `{item['module']}`: {item['error']}")
    else:
        lines.append("None.")
    lines += ["", "## Cycles", ""]
    if model["cycles"]:
        for cycle in model["cycles"][:20]:
            lines.append("- " + " ↔ ".join(f"`{name}`" for name in cycle))
    else:
        lines.append("None detected.")
    lines += ["", "Full data: `import-map.json`.", ""]
    return "\n".join(lines)


def render_flow_md(model: dict[str, Any]) -> str:
    lines = [
        "# Route Flow (static candidates)",
        "",
        "> Generated by `scripts/export_code_graph.py --write`; do not edit.",
        "> Not a runtime call graph. Tables are SQL literals in direct service modules.",
        "",
        "## Snapshot",
        "",
        "```text",
        f"routes:            {model['stats']['routes']}",
        f"mapped to module:  {model['stats']['mapped_to_module']}",
        f"with services:     {model['stats']['with_service']}",
        f"with tables:       {model['stats']['with_table']}",
        "```",
        "",
        "## Confidence",
        "",
        "```text",
    ]
    for key, value in sorted(model["stats"]["by_confidence"].items()):
        lines.append(f"{key}: {value}")
    lines += [
        "```",
        "",
        "## Sample routes",
        "",
        "| method | rule | source module | services | tables | confidence |",
        "|---|---|---|---|---|---|",
    ]
    for row in model["routes"][:40]:
        services = "<br>".join(f"`{s}`" for s in row["service_modules"][:3])
        tables = "<br>".join(f"`{t}`" for t in row["tables"][:3])
        lines.append(
            f"| {row['method']} | `{row['rule']}` | `{row['source_module'] or '?'}` | {services} | {tables} | {row['confidence']} |"
        )
    lines += ["", "Full data: `route-flow.json`.", "", "## Limits", ""]
    for limit in model["limits"]:
        lines.append(f"- {limit}")
    lines.append("")
    return "\n".join(lines)


def render_binding_md(model: dict[str, Any]) -> str:
    lines = [
        "# Binding Map (static declarations)",
        "",
        "> Generated by `scripts/export_code_graph.py --write`; do not edit.",
        "> Declared bindings only; not a runtime call graph.",
        "",
        "## Snapshot",
        "",
        "```text",
        f"bindings:          {model['stats']['bindings']}",
        f"unresolved target: {model['stats']['unresolved_target']}",
        f"unresolved dynamic: {model['stats'].get('unresolved_dynamic', 0)}",
        f"source SHA-256:    {model['_generated']['source_sha256']}",
        "```",
        "",
        "## By kind",
        "",
        "```text",
    ]
    for key, value in sorted(model["stats"]["by_kind"].items()):
        lines.append(f"{key}: {value}")
    lines += [
        "```",
        "",
        "## Bindings",
        "",
        "| kind | name | source | target | file:line | confidence |",
        "|---|---|---|---|---|---|",
    ]
    for row in model["bindings"][:80]:
        target = row["target_module"] or row["target_symbol"] or ""
        lines.append(
            f"| {row['kind']} | `{row['name']}` | `{row['source_module']}` | `{target}` | "
            f"`{row['file']}:{row['line']}` | {row['confidence']} |"
        )
    if len(model["bindings"]) > 80:
        lines.append(f"| … | {len(model['bindings']) - 80} more | | | | |")
    lines += ["", "## Unresolved dynamic dispatch", ""]
    unresolved = model.get("unresolved_dynamic") or []
    if unresolved:
        lines += ["| name | source | file:line | reason |", "|---|---|---|---|"]
        for row in unresolved[:60]:
            lines.append(f"| `{row['name']}` | `{row['source_module']}` | `{row['file']}:{row['line']}` | {row.get('reason','')} |")
        if len(unresolved) > 60:
            lines.append(f"| … | {len(unresolved) - 60} more | | |")
    else:
        lines.append("None.")
    lines += ["", "## Limits", ""]
    for limit in model["limits"]:
        lines.append(f"- {limit}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()

    import_model, flow_model, binding_model = build()
    outputs = {
        OUT_IMPORT_JSON: json.dumps(import_model, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        OUT_IMPORT_MD: render_import_md(import_model),
        OUT_FLOW_JSON: json.dumps(flow_model, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        OUT_FLOW_MD: render_flow_md(flow_model),
        OUT_BINDING_JSON: json.dumps(binding_model, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        OUT_BINDING_MD: render_binding_md(binding_model),
    }

    if args.write:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        for path, text in outputs.items():
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(ROOT)}")
        return 0

    if import_model.get("parse_errors"):
        for item in import_model["parse_errors"]:
            print(
                f"code-graph: parse error {item['module']}: {item['error']}",
                file=sys.stderr,
            )
        print("code-graph: parse errors must be zero", file=sys.stderr)
        return 1

    problems = []
    for path, expected in outputs.items():
        if not path.exists():
            problems.append(f"missing {path.relative_to(ROOT)}")
        elif path.read_text(encoding="utf-8") != expected:
            problems.append(f"stale {path.relative_to(ROOT)}")
    if problems:
        for problem in problems:
            print(f"code-graph: {problem}", file=sys.stderr)
        print("code-graph: run `python scripts/export_code_graph.py --write`", file=sys.stderr)
        return 1
    print("code-graph: up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
