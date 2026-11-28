#!/usr/bin/env python3
"""Check the machine-readable subsystem boundary map.

Warnings are printed but do not fail unless --strict is passed.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAP_PATH = ROOT / "docs" / "architecture" / "boundary-map.json"


def _imports(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".", 1)[0])
    return names


def _strings(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)]


def _paths(patterns: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in patterns:
        path = ROOT / raw
        if path.is_dir():
            found.extend(sorted(path.rglob("*.py")))
        elif path.is_file():
            found.append(path)
    return sorted({path for path in found if "__pycache__" not in path.parts})


def check_map(data: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for check in data.get("checks") or []:
        allowed = {str(item).replace("\\", "/") for item in check.get("allowed") or []}
        forbidden_imports = set(check.get("forbidden_imports") or [])
        forbidden_sql = [str(item).upper() for item in check.get("forbidden_sql") or []]
        for path in _paths(check.get("paths") or []):
            try:
                rel = str(path.relative_to(ROOT)).replace("\\", "/")
            except ValueError:
                rel = str(path).replace("\\", "/")
            if rel in allowed:
                findings.append(
                    {
                        "check": check["id"],
                        "severity": "warning",
                        "path": rel,
                        "message": f"allowed exception: {check.get('reason','')}",
                    }
                )
                continue
            imports = _imports(path)
            for name in sorted(imports & forbidden_imports):
                findings.append(
                    {
                        "check": check["id"],
                        "severity": check.get("severity", "error"),
                        "path": rel,
                        "message": f"forbidden import: {name}",
                    }
                )
            if forbidden_sql:
                text = "\n".join(_strings(path)).upper()
                for token in forbidden_sql:
                    if token in text:
                        findings.append(
                            {
                                "check": check["id"],
                                "severity": check.get("severity", "error"),
                                "path": rel,
                                "message": f"forbidden SQL token: {token}",
                            }
                        )
    return findings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    data = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    findings = check_map(data)
    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]
    if args.json:
        print(json.dumps({"errors": errors, "warnings": warnings, "all": findings}, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item['severity'].upper()} {item['check']} {item['path']}: {item['message']}")
        print(f"boundary-map: {len(errors)} errors, {len(warnings)} warnings")
    if errors or (args.strict and warnings):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
