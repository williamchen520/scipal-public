#!/usr/bin/env python3
"""Deterministic drift guard for governance §18.

Signals:
  G1 new core module with no inbound import      -> BLOCK (strict)
  G2 new function name similar to an existing one -> WARN
  G3 diff spans multiple module directories       -> WARN

This guard is deliberately separate from manifest schema validation.
"""
from __future__ import annotations

import argparse
import ast
import difflib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_PREFIXES = ("services/", "routes/", "code_rag/")
SKIP_MODULE_NAMES = {"__init__", "conftest"}
SKIP_FUNCTION_NAMES = {
    "main", "run", "get", "post", "put", "delete", "patch",
    "assess", "collect", "evaluate", "transition", "decision",
    "open", "close", "submit", "status", "cancel", "list", "create",
    "update", "handle", "process", "start", "stop", "render", "load",
}
COMMON_NAME_MIN = 5
SIMILARITY_WARN = 0.80


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def diff_status(base: str) -> list[tuple[str, str]]:
    args = ["diff", "--name-status", "--no-renames"]
    args.append(f"{base}...HEAD" if base else "--cached")
    rows = []
    for line in git(*args).stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            rows.append((parts[0].strip(), parts[1].strip()))
    return rows


def module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def parse_imports(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (SyntaxError, OSError):
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if base:
                names.add(base)
            for alias in node.names:
                names.add(f"{base}.{alias.name}" if base else alias.name)
    return names


def imported_by_any(module: str, new_path: Path) -> list[str]:
    """Find files importing module. Tests count; the new file itself does not."""
    hits: list[str] = []
    for path in ROOT.rglob("*.py"):
        if path == new_path or any(part in {".git", "__pycache__", "venv", "venv_sciPal_py312"} for part in path.parts):
            continue
        names = parse_imports(path)
        if any(name == module or name.startswith(module + ".") for name in names):
            hits.append(path.relative_to(ROOT).as_posix())
    return hits


def new_functions(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (SyntaxError, OSError):
        return []
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = node.name
            if name.startswith("__") and name.endswith("__"):
                continue
            if name in SKIP_FUNCTION_NAMES or len(name) < COMMON_NAME_MIN:
                continue
            names.append(name)
    return sorted(set(names))


def existing_functions(exclude: set[Path]) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for path in ROOT.rglob("*.py"):
        if path in exclude:
            continue
        if any(part in {".git", "__pycache__", "venv", "venv_sciPal_py312"} for part in path.parts):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except (SyntaxError, OSError):
            continue
        rel = path.relative_to(ROOT).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = node.name
                if name.startswith("__") and name.endswith("__"):
                    continue
                if name in SKIP_FUNCTION_NAMES or len(name) < COMMON_NAME_MIN:
                    continue
                found.append((name, rel))
    return found


def normalize(name: str) -> str:
    return name.replace("_", "").replace("-", "").lower()


def similar_functions(new_paths: list[Path]) -> list[dict]:
    existing = existing_functions(set(new_paths))
    results: list[dict] = []
    for path in new_paths:
        for name in new_functions(path):
            best = None
            best_ratio = 0.0
            norm = normalize(name)
            for old_name, old_path in existing:
                ratio = difflib.SequenceMatcher(None, norm, normalize(old_name)).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best = (old_name, old_path)
            if best is not None and best_ratio >= SIMILARITY_WARN:
                results.append(
                    {
                        "name": name,
                        "path": path.relative_to(ROOT).as_posix(),
                        "similar_to": best[0],
                        "existing_path": best[1],
                        "ratio": round(best_ratio, 3),
                    }
                )
    return sorted(results, key=lambda item: item["ratio"], reverse=True)[:20]


def module_scope(rel: str) -> str | None:
    parts = Path(rel).parts
    if not parts:
        return None
    if parts[0] == "services" and len(parts) >= 2:
        return f"services/{parts[1]}"
    if parts[0] == "plugins" and len(parts) >= 2:
        return f"plugins/{parts[1]}"
    if parts[0] in {"routes", "code_rag", "mcp_server"}:
        return parts[0]
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="", help="git base, e.g. origin/dev")
    parser.add_argument("--strict", action="store_true", help="block G1")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    statuses = diff_status(args.base)
    changed = [rel for _status, rel in statuses]
    added = [
        rel
        for status, rel in statuses
        if status == "A" and rel.endswith(".py") and not rel.startswith(("tests/", "scripts/"))
    ]
    new_paths = [ROOT / rel for rel in added]

    missing_imports = []
    for path in new_paths:
        if path.name in {"__init__.py", "conftest.py"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        if not rel.startswith(CORE_PREFIXES):
            continue
        mod = module_name(path)
        if not imported_by_any(mod, path):
            missing_imports.append({"path": rel, "module": mod})

    similar = similar_functions(new_paths)

    scopes = sorted({scope for rel in changed if (scope := module_scope(rel))})
    radius_warn = len(scopes) >= 2

    blocked = bool(missing_imports) and args.strict
    result = {
        "level": "BLOCK" if blocked else ("WARN" if missing_imports or similar or radius_warn else "OK"),
        "new_modules_without_import": missing_imports,
        "similar_functions": similar,
        "module_scopes": scopes,
        "module_radius": len(scopes),
        "radius_warn": radius_warn,
        "strict": args.strict,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("===== drift guard =====")
        print(f"level={result['level']}")
        print(f"new_modules={len(added)}")
        for item in missing_imports:
            print(f"NEW_MODULE_WITHOUT_IMPORT: {item['path']} ({item['module']})")
        for item in similar:
            print(
                f"SIMILAR_FUNCTION: {item['path']}::{item['name']} ~ "
                f"{item['existing_path']}::{item['similar_to']} ratio={item['ratio']}"
            )
        print(f"module_radius={len(scopes)} scopes={','.join(scopes) if scopes else '-'}")
        if radius_warn:
            print("RADIUS_WARNING: change spans >=2 module directories")
        if blocked:
            print("BLOCK: new core module has no inbound import (add a test/consumer or justify the export)")
        elif not (missing_imports or similar or radius_warn):
            print("DRIFT_GUARD_OK")

    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
