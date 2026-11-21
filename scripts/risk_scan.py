#!/usr/bin/env python3
# sql_guard: allow-file
# Risk scanner declares destructive SQL patterns; it does not execute SQL.
"""Advisory change-risk scanner.

This is R1/R2 in docs/sdd/CHANGE-RISK-PLAN.md: it reports risk domains from a
diff and checks whether risk/change.json exists. It does NOT block merges yet.

Usage:
  python scripts/risk_scan.py --staged
  python scripts/risk_scan.py --base origin/dev --head HEAD
  python scripts/risk_scan.py --base origin/dev --head HEAD --strict
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DESTRUCTIVE = re.compile(r"\b(DROP\s+(DATABASE|TABLE|SCHEMA)|TRUNCATE\s+TABLE|DELETE\s+FROM)\b", re.I)
SCHEMA = re.compile(r"\b(CREATE|ALTER)\s+TABLE\b|\bmigration\b", re.I)
AUTH = re.compile(r"\b(tenant_id|workspace_id|Authorization|auth_required|is_admin)\b", re.I)
RETRIEVAL = re.compile(r"\b(embedding|pgvector|vector_dimension|index_rebuild|chunk|rerank)\b", re.I)
ORCHESTRATION = re.compile(r"\b(mcp|watch|cron|retry|timeout|subprocess|thread)\b", re.I)
SECRET = re.compile(r"(BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|sk-[A-Za-z0-9]{16,}|xox[baprs]-)")

PATH_DOMAINS = (
    (("migrations/", "build_db/", ".sql"), "database"),
    (("auth", "tenant", "tenancy", "workspace", "permission"), "auth"),
    (("code_rag/", "embedding", "vector", "search"), "retrieval"),
    (("mcp", "watch", "cron"), "orchestration"),
)


def classify_path(path: str) -> list[str]:
    found = []
    lowered = path.lower()
    for needles, domain in PATH_DOMAINS:
        if any(needle in lowered for needle in needles):
            found.append(domain)
    return sorted(set(found))


def classify_text(path: str, text: str) -> list[dict]:
    findings = []
    if DESTRUCTIVE.search(text):
        findings.append({"domain": "database", "severity": "critical", "path": path, "reason": "destructive SQL"})
    if SCHEMA.search(text):
        findings.append({"domain": "database", "severity": "high", "path": path, "reason": "schema change"})
    if AUTH.search(text):
        findings.append({"domain": "auth", "severity": "high", "path": path, "reason": "auth/tenant reference"})
    if RETRIEVAL.search(text):
        findings.append({"domain": "retrieval", "severity": "warn", "path": path, "reason": "retrieval/vector reference"})
    if ORCHESTRATION.search(text):
        findings.append({"domain": "orchestration", "severity": "warn", "path": path, "reason": "orchestration reference"})
    if SECRET.search(text):
        findings.append({"domain": "secrets", "severity": "critical", "path": path, "reason": "secret-like string"})
    return findings


def changed_paths(base: str | None, head: str | None, staged: bool) -> list[str]:
    if staged:
        cmd = ["git", "-C", str(ROOT), "diff", "--cached", "--name-only"]
    else:
        if not base:
            base = "HEAD~1"
        head = head or "HEAD"
        cmd = ["git", "-C", str(ROOT), "diff", "--name-only", f"{base}...{head}"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip())
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def read_at_head(path: str, head: str | None, staged: bool) -> str:
    if staged:
        return (ROOT / path).read_text(encoding="utf-8", errors="replace")
    result = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{head or 'HEAD'}:{path}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout if result.returncode == 0 else ""


def load_declaration() -> dict:
    path = ROOT / "risk" / "change.json"
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def scan(base: str | None, head: str | None, staged: bool) -> dict:
    paths = changed_paths(base, head, staged)
    findings = []
    for path in paths:
        text = read_at_head(path, head, staged)
        findings.extend(classify_text(path, text))
        for domain in classify_path(path):
            findings.append({"domain": domain, "severity": "warn", "path": path, "reason": "path classification"})
    # Deduplicate identical findings.
    unique = {(f["domain"], f["severity"], f["path"], f["reason"]): f for f in findings}
    findings = list(unique.values())
    declaration = load_declaration()
    missing = []
    if findings and not declaration:
        missing.append("risk/change.json is missing")
    if declaration:
        for field in ("domains", "operations", "blast_radius", "reversible", "unknowns", "required_confirmations"):
            if field not in declaration:
                missing.append(f"risk/change.json missing field: {field}")
    return {
        "advisory": True,
        "base": base,
        "head": head,
        "staged": staged,
        "changed_paths": paths,
        "findings": findings,
        "declaration": declaration,
        "missing": missing,
        "requires_declaration": bool(findings),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--strict", action="store_true", help="exit 2 when a declaration is required but incomplete")
    args = parser.parse_args()
    result = scan(args.base, args.head, args.staged)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.strict and result["requires_declaration"] and result["missing"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
