#!/usr/bin/env python3
"""W1.2 route SQL inventory.

Reports SQL-bearing source in `routes/`; it does not move code. The output is a
migration list for route -> service slices.
"""
from __future__ import annotations

import argparse
import ast
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_RE = re.compile(r"\b(SELECT|INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    snippet: str


def scan_file(path: Path, root: Path) -> list[Hit]:
    rel = path.relative_to(root).as_posix()
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except SyntaxError:
        return []
    out: list[Hit] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        if SQL_RE.search(node.value):
            out.append(Hit(rel, getattr(node, "lineno", 0), node.value.strip().splitlines()[0][:160]))
    return out


def scan_tree(root: Path = ROOT) -> list[Hit]:
    hits: list[Hit] = []
    for path in sorted((root / "routes").rglob("*.py")):
        hits.extend(scan_file(path, root))
    return hits


def render(hits: list[Hit]) -> str:
    by_file: dict[str, list[Hit]] = {}
    for item in hits:
        by_file.setdefault(item.path, []).append(item)
    lines = [
        "# W1.2 Route SQL 收编清单",
        "",
        "> 自动生成：`scripts/route_sql_audit.py`",
        "> 范围：`routes/**/*.py`",
        "> 性质：存量清单，不是修复",
        "",
        "## 汇总",
        "",
        "```text",
        f"route files with SQL: {len(by_file)}",
        f"SQL hits: {len(hits)}",
        "```",
        "",
        "## 按文件",
        "",
        "| 文件 | 命中 | 行 | 片段 |",
        "|---|---|---|---|",
    ]
    for path in sorted(by_file):
        for item in by_file[path]:
            lines.append(f"| `{path}` | {len(by_file[path])} | {item.line} | `{item.snippet}` |")
    lines += [
        "",
        "## 处置建议",
        "",
        "```text",
        "按 route family 切片：",
        "  abstracts / evidence / agent_tasks / ...",
        "每片：route -> service，保持行为，补测试。",
        "不接收：",
        "  “只是 SELECT”",
        "  “路由简单，就留在路由”",
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", default="")
    args = parser.parse_args()
    hits = scan_tree()
    if args.write:
        Path(args.write).write_text(render(hits), encoding="utf-8", newline="\n")
    else:
        for item in hits:
            print(f"{item.path}:{item.line}: {item.snippet}")
    print(f"route_sql_hits={len(hits)} files={len({x.path for x in hits})}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
