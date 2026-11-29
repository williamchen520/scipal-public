#!/usr/bin/env python3
"""W1.3 runtime SQLite inventory.

Reports SQLite references in runtime paths. It does not delete offline
`build_db/` tools; the P0 scope explicitly keeps them as legacy.
"""
from __future__ import annotations

import argparse
import ast
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN = ("services", "routes", "mcp_server")
PATTERN = re.compile(r"sqlite3|sqlite_|SQLite", re.IGNORECASE)


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    kind: str
    snippet: str


def classify(text: str) -> str:
    if "import sqlite3" in text or "sqlite3.connect" in text:
        return "runtime_import"
    if "install_sqlite_guard" in text:
        return "guard"
    return "reference"


def scan_file(path: Path, root: Path) -> list[Hit]:
    rel = path.relative_to(root).as_posix()
    hits: list[Hit] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        if PATTERN.search(line):
            hits.append(Hit(rel, lineno, classify(line), line.strip()[:180]))
    return hits


def scan_tree(root: Path = ROOT) -> list[Hit]:
    hits: list[Hit] = []
    for base in SCAN:
        for path in sorted((root / base).rglob("*.py")):
            hits.extend(scan_file(path, root))
    return hits


def guard_installed(root: Path = ROOT) -> bool:
    app = root / "api_server_factory.py"
    if app.exists() and "install_sqlite_guard()" in app.read_text(encoding="utf-8"):
        return True
    for base in SCAN:
        for path in (root / base).rglob("*.py"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            if "install_sqlite_guard()" in text and "def install_sqlite_guard" not in text:
                return True
    return False


def render(hits: list[Hit], installed: bool) -> str:
    by_file: dict[str, list[Hit]] = {}
    for hit in hits:
        by_file.setdefault(hit.path, []).append(hit)
    imports = sum(1 for hit in hits if hit.kind == "runtime_import")
    lines = [
        "# W1.3 运行时 SQLite 盘点",
        "",
        "> 自动生成：`scripts/sqlite_runtime_audit.py`",
        "> 范围：`services/` `routes/` `mcp_server/`",
        "> 不含：`build_db/`（离线 legacy）、`tests/`、`scripts/`",
        "",
        "## 汇总",
        "",
        "```text",
        f"runtime sqlite references: {len(hits)}",
        f"runtime imports/connect: {imports}",
        f"install_sqlite_guard() wired: {installed}",
        "```",
        "",
        "## 解释",
        "",
        "```text",
        "runtime_import: 直接 import sqlite3 或 sqlite3.connect",
        "reference: 注释/兼容说明/路径参数等",
        "guard: 运行时 guard 本身",
        "```",
        "",
        "## 按文件",
        "",
        "| 文件 | 引用数 | import/connect |",
        "|---|---|---|",
    ]
    for path in sorted(by_file):
        count = len(by_file[path])
        imports_for_file = sum(1 for hit in by_file[path] if hit.kind == "runtime_import")
        lines.append(f"| `{path}` | {count} | {imports_for_file} |")
    lines += [
        "",
        "## 判断",
        "",
        "```text",
        "services/db/sqlite_guard.py 是运行时 guard",
        "guard 未在 app factory 调用时，生产并不会自动拒绝 sqlite",
        "build_db/ 仍是离线 legacy，不在本报告范围",
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", default="")
    args = parser.parse_args()
    hits = scan_tree()
    installed = guard_installed()
    if args.write:
        Path(args.write).write_text(render(hits, installed), encoding="utf-8", newline="\n")
    else:
        for hit in hits:
            print(f"{hit.path}:{hit.line}: {hit.kind}: {hit.snippet}")
    print(f"sqlite_refs={len(hits)} imports={sum(1 for h in hits if h.kind == 'runtime_import')} guard={installed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
