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
SQL_CHECKS = {
    "I5": (
        "SELECT c.claim_id FROM claims.claim_cards c "
        "WHERE c.scope = 'formal' AND ("
        "NOT EXISTS (SELECT 1 FROM claims.claim_card_evidence e WHERE e.claim_id = c.claim_id) "
        "OR EXISTS (SELECT 1 FROM claims.claim_card_evidence e "
        "WHERE e.claim_id = c.claim_id AND (e.corpus_snapshot_id IS NULL OR e.corpus_snapshot_id = '')))"
    ),
    "I10": (
        "SELECT e.event_id FROM claims.claim_card_events e "
        "WHERE NOT EXISTS (SELECT 1 FROM public.audit_events a "
        "WHERE a.aggregate_id = e.claim_id AND a.created_at >= e.created_at::timestamptz)"
    ),
    "I6": (
        "SELECT c.claim_id FROM claims.claim_cards c "
        "JOIN arbitration.cases a ON a.subject_type = 'claim' AND a.subject_id = c.claim_id "
        "WHERE c.scope = 'formal' AND a.state = 'disputed'"
    ),
    "I8": (
        "SELECT e.event_id FROM claims.claim_card_events e "
        "WHERE e.action IN ('accept','reject','arbitrate','rerun','publish') "
        "AND (e.actor IS NULL OR e.actor = '' OR e.actor IN ('system','agent'))"
    ),
    "I4": (
        "SELECT c.claim_id FROM claims.claim_cards c "
        "WHERE c.scope = 'formal' AND NOT EXISTS ("
        "SELECT 1 FROM public.audit_events a WHERE a.aggregate_id = c.claim_id "
        "AND (a.action ILIKE '%scope%' OR a.action ILIKE '%formal%'))"
    ),
    "I7": (
        "SELECT task_id FROM public.agent_tasks "
        "WHERE status = 'completed' AND (error_code IS NOT NULL OR error_message IS NOT NULL)"
    ),
}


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
    for folder in (
        "dsh",
        "orchestration",
        "services/orchestration",
        "mcp_server",
        "packages/dsh-scipal",
    ):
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


def _sql_rows(dsn: str, sql: str) -> list[str]:
    import psycopg
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(sql).fetchall()
    return [str(row[0]) for row in rows]


def run(root: Path = ROOT, dsn: str | None = None) -> dict:
    spec = json.loads((root / "contract/hitl.spec.json").read_text(encoding="utf-8"))
    results = []
    for invariant in spec["invariants"]:
        iid = invariant["id"]
        if iid in SQL_CHECKS and dsn:
            hits = _sql_rows(dsn, SQL_CHECKS[iid])
            results.append({"id": iid, "status": "fail" if hits else "pass", "hits": hits[:20]})
        elif iid in CHECKS:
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
    parser.add_argument("--dsn", default=None)
    args = parser.parse_args()
    result = run(dsn=args.dsn)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else render(result))
    return 1 if result["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
