#!/usr/bin/env python3
"""Guard the DSH-facing MCP surface against direct database secret exposure.

This is a repository-level static gate. It does not prove OS/container
isolation, but it catches regressions where DSH MCP config or a mounted MCP
server source starts carrying DB DSNs or code-rag imports again.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "packages" / "dsh-scipal" / "cordis.patch.yml"
CONTRACT = ROOT / "packages" / "dsh-scipal" / "bridge-contract.json"
SECRET_KEY_RE = re.compile(r"(DSN|PASSWORD|SECRET|HUMAN_ACTION|API_TOKEN|INTERNAL_TOKEN)", re.I)
SOURCE_FORBIDDEN = (
    "psycopg",
    "from code_rag",
    "import code_rag",
    "SCIPAL_CORE_DSN",
    "SCIPAL_CODE_DSN",
    "SCIPAL_PG_DSN",
)


def _check_config() -> list[str]:
    issues: list[str] = []
    if not CONFIG.exists():
        return [f"{CONFIG.relative_to(ROOT)}: missing"]
    for lineno, raw in enumerate(CONFIG.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"^\s*([A-Z0-9_]+)\s*:", raw)
        if match and SECRET_KEY_RE.search(match.group(1)):
            issues.append(
                f"{CONFIG.relative_to(ROOT)}:{lineno}: direct secret-like env key {match.group(1)}"
            )
    return issues


def check(require_contract: bool = True) -> list[str]:
    issues = _check_config()
    if not CONTRACT.exists():
        return issues + ([f"{CONTRACT.relative_to(ROOT)}: missing"] if require_contract else [])
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    for item in contract.get("servers", []):
        script = ROOT / str(item.get("script") or "")
        if not script.exists():
            issues.append(f"{script.relative_to(ROOT)}: missing mounted MCP script")
            continue
        text = script.read_text(encoding="utf-8", errors="replace")
        for needle in SOURCE_FORBIDDEN:
            if needle in text:
                issues.append(f"{script.relative_to(ROOT)}: contains {needle}")
    return issues


def main() -> int:
    issues = check()
    if issues:
        for issue in issues:
            print(f"ERROR {issue}")
        return 1
    print("DSH secret exposure guard: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
