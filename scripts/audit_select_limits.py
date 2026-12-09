"""DOS-10: inventory runtime SELECT statements without LIMIT."""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ("services", "routes", "build_db")
SKIP_PARTS = ("scripts", "tests", "__pycache__")


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    snippet: str


def _is_list_select(sql: str) -> bool:
    text = " ".join(sql.upper().split())
    if "SELECT" not in text or "FROM" not in text or "LIMIT" in text:
        return False
    if text.startswith("INSERT ") or text.startswith("UPDATE ") or text.startswith("DELETE "):
        return False
    # Aggregate-only queries are bounded by definition.
    if text.startswith("SELECT COUNT("):
        return False
    return True


def scan(path: Path) -> list[Hit]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except SyntaxError:
        return []
    hits: list[Hit] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        for offset, raw in enumerate(node.value.splitlines() or [node.value]):
            if _is_list_select(raw):
                hits.append(Hit(
                    path.relative_to(ROOT).as_posix(),
                    getattr(node, "lineno", 0) + offset,
                    raw.strip()[:160],
                ))
    return hits


def scan_tree(root: Path = ROOT) -> list[Hit]:
    hits: list[Hit] = []
    for base in SCAN_DIRS:
        for path in sorted((root / base).rglob("*.py")):
            if any(part in path.parts for part in SKIP_PARTS):
                continue
            hits.extend(scan(path))
    return hits


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail when any hit remains")
    args = parser.parse_args()
    hits = scan_tree()
    for hit in hits:
        print(f"{hit.path}:{hit.line}: {hit.snippet}")
    print(f"DOS10_SELECTS_WITHOUT_LIMIT={len(hits)}")
    if args.check and hits:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
