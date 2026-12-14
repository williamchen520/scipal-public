"""5A-2 ratchet: production print() calls may only decrease."""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = Path("docs/architecture/print-baseline.json")
ROOTS = ("services", "routes", "mcp_server")


class _PrintVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.count = 0

    def visit_If(self, node: ast.If) -> None:
        test = node.test
        if (
            isinstance(test, ast.Compare)
            and isinstance(test.left, ast.Name)
            and test.left.id == "__name__"
            and len(test.comparators) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value == "__main__"
        ):
            return
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id == "print":
            self.count += 1
        self.generic_visit(node)


def scan(root: Path = ROOT) -> dict:
    files: list[Path] = []
    for name in ROOTS:
        path = root / name
        if path.exists():
            files.extend(path.rglob("*.py"))
    files.extend(root.glob("*.py"))
    total = 0
    per_file: dict[str, int] = {}
    for path in files:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        visitor = _PrintVisitor()
        visitor.visit(tree)
        count = visitor.count
        if count:
            per_file[str(path.relative_to(root))] = count
            total += count
    return {"total": total, "files": len(per_file), "by_file": dict(sorted(per_file.items()))}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--accept-worse", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    current = scan(ROOT)
    path = ROOT / BASELINE
    baseline = json.loads(path.read_text(encoding="utf-8"))
    if args.write:
        if current["total"] > baseline["total"] and not args.accept_worse:
            print(f"ERROR print calls increased: {current['total']} > {baseline['total']}")
            return 1
        path.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}")
        return 0
    if args.json:
        print(json.dumps(current, ensure_ascii=False, indent=2))
    else:
        print(f"print calls={current['total']} files={current['files']} baseline={baseline['total']}")
    if current["total"] > baseline["total"]:
        print(f"REGRESSION print calls {current['total']} > {baseline['total']}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
