#!/usr/bin/env python3
"""Hard boundary between the app base and scripts/."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ROOTS = ("services", "routes", "plugins")
APP_FILES = ("api_server.py", "api_server_factory.py")
APP_IMPORT_ALLOWLIST = ROOT / "scripts" / "app_script_import_allowlist.txt"
SQLITE_ALLOWLIST = ROOT / "scripts" / "sqlite_script_allowlist.txt"
SQLITE_PATTERN = re.compile(r"sqlite3\.connect\(")


def _read_allowlist(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def _read_tiered_allowlist(path: Path) -> dict[str, set[str]]:
    tiers: dict[str, set[str]] = {}
    current = "unclassified"
    if not path.exists():
        return tiers
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip()
            continue
        tiers.setdefault(current, set()).add(line)
    return tiers


def _app_files() -> list[Path]:
    files: list[Path] = []
    for base in APP_ROOTS:
        files.extend((ROOT / base).rglob("*.py"))
    files.extend(ROOT / name for name in APP_FILES if (ROOT / name).exists())
    return files


def _imports(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "scripts" or alias.name.startswith("scripts."):
                    found.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "scripts" or node.module.startswith("scripts."):
                found.add(node.module)
    return found


def main() -> int:
    app_allow = _read_allowlist(APP_IMPORT_ALLOWLIST)
    sqlite_tiers = _read_tiered_allowlist(SQLITE_ALLOWLIST)
    sqlite_allow = {item for values in sqlite_tiers.values() for item in values}
    failures: list[str] = []

    for path in _app_files():
        rel = path.relative_to(ROOT).as_posix()
        for module in sorted(_imports(path)):
            key = f"{rel}:{module}"
            if key not in app_allow:
                failures.append(f"app import of scripts: {key}")

    sqlite_files = sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "scripts").rglob("*.py")
        if SQLITE_PATTERN.search(path.read_text(encoding="utf-8", errors="ignore"))
    )
    for rel in sqlite_files:
        if rel not in sqlite_allow:
            failures.append(f"unregistered script sqlite: {rel}")

    if failures:
        print("SCRIPTS_BOUNDARY_FAILED")
        for item in failures:
            print(item)
        print("update allowlists only after an explicit boundary review")
        return 1
    tier_summary = ",".join(
        f"{tier}:{len(values)}" for tier, values in sorted(sqlite_tiers.items())
    )
    print(
        f"SCRIPTS_BOUNDARY_OK app_imports={len(app_allow)} "
        f"script_sqlite={len(sqlite_files)} tiers={tier_summary}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
