"""C-03 invariant sweep (incremental).

Static checks for I2/I3/I9/I11; SQL checks are listed as manual until their
queries are reviewed against the live schema.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "contract/hitl.spec.json"
WRITE_RE = re.compile(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+([a-zA-Z_][\w.]*)", re.I)
STATIC_IDS = {"I2", "I3", "I9", "I11"}
SQL_IDS = {"I1", "I4", "I5", "I6", "I7", "I8", "I10"}


def _imports(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def _sql_writes(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return {match.group(2).lower() for match in WRITE_RE.finditer(text)}


def check_i2(root: Path) -> list[str]:
    forbidden = ("services.claims", "services.review", "services.agents")
    hits = []
    for path in (root / "services/arbitration").glob("*.py"):
        for name in _imports(path):
            if name.startswith(forbidden):
                hits.append(f"{path.relative_to(root)} imports {name}")
    return hits


def check_i3(root: Path) -> list[str]:
    hits = []
    for path in (root / "services/agents").glob("*.py"):
        for table in _sql_writes(path):
            if table.startswith("arbitration."):
                hits.append(f"{path.relative_to(root)} writes {table}")
    return hits


def check_i9(root: Path) -> list[str] | None:
    hits = []
    seen = False
    for folder in ("dsh", "orchestration", "services/orchestration"):
        base = root / folder
        if not base.exists():
            continue
        seen = True
        for path in base.rglob("*.py"):
            for table in _sql_writes(path):
                if table.startswith(("claims.", "publication.", "arbitration.")):
                    hits.append(f"{path.relative_to(root)} writes {table}")
    return hits if seen else None


def check_i11(root: Path) -> list[str] | None:
    hits = []
    seen = False
    for folder in ("harness", "services/harness", "dsh/harness"):
        base = root / folder
        if not base.exists():
            continue
        seen = True
        for path in base.rglob("*.py"):
            for table in _sql_writes(path):
                if table.startswith(("claims.", "publication.", "arbitration.")):
                    hits.append(f"{path.relative_to(root)} writes {table}")
    return hits if seen else None


CHECKS = {"I2": check_i2, "I3": check_i3, "I9": check_i9, "I11": check_i11}


def run(root: Path = ROOT) -> dict:
    spec = json.loads((root / "contract/hitl.spec.json").read_text(encoding="utf-8"))
    results = []
    for invariant in spec["invariants"]:
        iid = invariant["id"]
        if iid in CHECKS:
            hits = CHECKS[iid](root)
            if hits is None:
                results.append({"id": iid, "status": "skipped", "hits": []})
            else:
                results.append({"id": iid, "status": "fail" if hits else "pass", "hits": hits})
        else:
            results.append({"id": iid, "status": "manual", "hits": []})
    return {
        "total": len(results),
        "pass": sum(item["status"] == "pass" for item in results),
        "fail": sum(item["status"] == "fail" for item in results),
        "manual": sum(item["status"] == "manual" for item in results),
        "skipped": sum(item["status"] == "skipped" for item in results),
        "results": results,
    }


def render(result: dict) -> str:
    lines = [
        f"invariants: {result['total']} pass={result['pass']} "
        f"fail={result['fail']} manual={result['manual']} skipped={result['skipped']}"
    ]
    for item in result["results"]:
        lines.append(f"{item['id']}: {item['status']}")
        for hit in item["hits"]:
            lines.append(f"  - {hit}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else render(result))
    return 1 if result["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
