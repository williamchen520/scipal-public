"""Static binding extraction for the code graph.

This is deliberately conservative. It extracts *declared* bindings, not runtime
calls:
  - pyproject.toml entry points
  - JSON config keys that name modules/tools
  - register*() calls
  - @mcp.tool / @register / @inject decorators
  - SCIPAL_* environment reads

Unresolved dynamic dispatch is not guessed.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_ROOTS = ("config", "deploy", "plugins")
BINDING_ROOTS = ("routes", "services", "code_rag", "build_db", "plugins", "mcp_server")
CONFIG_SUFFIXES = {".json"}


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _module_for(path: Path) -> str:
    try:
        rel = path.relative_to(ROOT).with_suffix("")
    except ValueError:
        return ""
    return ".".join(rel.parts)


def _target_module(value: Any, modules: set[str]) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    for candidate in (text, text.split(":", 1)[0], text.replace("/", ".")):
        if candidate in modules:
            return candidate
    return text if text.startswith(("routes.", "services.", "plugins.")) else ""


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _literal(node: ast.AST) -> str:
    if isinstance(node, ast.Constant):
        return str(node.value)
    return ""


def scan_source(module: str, path: Path, modules: set[str]) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    rows: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for deco in node.decorator_list:
                func = deco.func if isinstance(deco, ast.Call) else deco
                name = _call_name(func)
                owner = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else ""
                if name in {"tool", "register", "inject"} or owner in {"mcp", "registry"}:
                    rows.append(
                        {
                            "kind": "decorator",
                            "name": f"{owner + '.' if owner else ''}{name}",
                            "source_module": module,
                            "target_symbol": node.name,
                            "target_module": "",
                            "file": _rel(path),
                            "line": getattr(node, "lineno", 0),
                            "confidence": "heuristic",
                        }
                    )
        elif isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name.startswith("register") and node.args:
                arg = node.args[0]
                target = _literal(arg)
                if not target and isinstance(arg, ast.Call):
                    target = _call_name(arg.func)
                if not target and isinstance(arg, ast.Name):
                    target = arg.id
                if target:
                    rows.append(
                        {
                            "kind": "registry",
                            "name": name,
                            "source_module": module,
                            "target_symbol": target,
                            "target_module": _target_module(target, modules),
                            "file": _rel(path),
                            "line": getattr(node, "lineno", 0),
                            "confidence": "heuristic",
                        }
                    )
            if name in {"get", "getenv"} and node.args:
                env_name = _literal(node.args[0])
                if env_name.startswith("SCIPAL_"):
                    rows.append(
                        {
                            "kind": "env",
                            "name": env_name,
                            "source_module": module,
                            "target_symbol": "",
                            "target_module": "",
                            "file": _rel(path),
                            "line": getattr(node, "lineno", 0),
                            "confidence": "exact",
                        }
                    )
    return rows


def scan_pyproject(path: Path) -> list[dict[str, Any]]:
    try:
        import tomllib

        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    rows = []
    project = data.get("project", {})
    entry_points = project.get("entry-points", {}) if isinstance(project, dict) else {}
    for group, entries in entry_points.items() if isinstance(entry_points, dict) else []:
        if not isinstance(entries, dict):
            continue
        for name, value in entries.items():
            rows.append(
                {
                    "kind": "entry_point",
                    "name": f"{group}:{name}",
                    "source_module": "",
                    "target_symbol": str(value),
                    "target_module": _target_module(value, set()),
                    "file": _rel(path),
                    "line": 0,
                    "confidence": "exact",
                }
            )
    return rows


def _walk_config(value: Any, path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            p = f"{path}.{key}" if path else str(key)
            if isinstance(child, str) and key.lower() in {
                "module",
                "handler",
                "tool",
                "class",
                "plugin",
                "factory",
            }:
                found.append((p, child))
            else:
                found.extend(_walk_config(child, p))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(_walk_config(child, f"{path}[{index}]"))
    return found


def scan_json_configs() -> list[dict[str, Any]]:
    rows = []
    for root_name in CONFIG_ROOTS:
        root = ROOT / root_name
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.json")):
            if any(part in {"node_modules", ".git", "__pycache__"} for part in path.parts):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for key, value in _walk_config(data):
                rows.append(
                    {
                        "kind": "config",
                        "name": key,
                        "source_module": "",
                        "target_symbol": value,
                        "target_module": _target_module(value, set()),
                        "file": _rel(path),
                        "line": 0,
                        "confidence": "exact",
                    }
                )
    return rows


def build_bindings(modules: dict[str, Path]) -> dict[str, Any]:
    module_set = set(modules)
    rows = []
    discovered = dict(modules)
    for root_name in BINDING_ROOTS:
        root = ROOT / root_name
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            discovered.setdefault(_module_for(path), path)
            module_set.add(_module_for(path))
    for module, path in sorted(discovered.items()):
        rows.extend(scan_source(module, path, module_set))
    pyproject = ROOT / "pyproject.toml"
    if pyproject.exists():
        rows.extend(scan_pyproject(pyproject))
    rows.extend(scan_json_configs())
    # Deduplicate by binding identity.
    unique = {}
    for row in rows:
        key = (row["kind"], row["name"], row["source_module"], row["target_symbol"], row["file"], row["line"])
        unique[key] = row
    rows = sorted(unique.values(), key=lambda r: (r["kind"], r["source_module"], r["name"], r["file"], r["line"]))
    digest = hashlib.sha256()
    for row in rows:
        digest.update(json.dumps(row, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return {
        "_generated": {
            "do_not_edit": True,
            "generated_by": "scripts/code_graph_bindings.py",
            "source": "AST decorators/register calls, pyproject entry points, JSON config, SCIPAL_* env",
            "source_sha256": digest.hexdigest(),
        },
        "bindings": rows,
        "stats": {
            "bindings": len(rows),
            "by_kind": {kind: sum(1 for row in rows if row["kind"] == kind) for kind in sorted({row["kind"] for row in rows})},
            "unresolved_target": sum(1 for row in rows if not row["target_module"] and row["target_symbol"]),
        },
        "limits": [
            "Static declarations only; not a runtime call graph.",
            "Dynamic importlib/getattr/string dispatch is unresolved.",
            "JSON/TOML only; YAML config is not parsed yet.",
        ],
    }
