#!/usr/bin/env python3
"""Guard against new unqualified legacy claim/publication table references."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEGACY = (
    "claim_cards",
    "claim_card_evidence",
    "claim_card_events",
    "artifact_manifest",
    "artifact_revisions",
    "artifact_manifest_events",
    "viewpoint_entries",
    "viewpoint_index",
    "viewpoint_outbox",
)
PATTERN = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE|TABLE)\s+(?:(?:public|lib_ws_default)\s*\.\s*)?("
    + "|".join(LEGACY)
    + r")\b",
    re.IGNORECASE,
)
EXEMPT = {
    "services/claims",
    "services/artifacts/manifest.py",
    "services/proposals/viewpoint_outbox.py",
}


def _exempt(rel: str) -> bool:
    return any(rel == item or rel.startswith(item.rstrip("/") + "/") for item in EXEMPT)


def main() -> int:
    findings: list[str] = []
    for base in (ROOT / "services", ROOT / "routes"):
        for path in base.rglob("*.py"):
            rel = path.relative_to(ROOT).as_posix()
            if _exempt(rel):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(text.splitlines(), 1):
                if PATTERN.search(line):
                    findings.append(f"{rel}:{lineno}: {line.strip()[:180]}")
    if findings:
        print("SCHEMA_MIGRATION_GUARD_FAILED")
        for item in findings:
            print(item)
        return 1
    print("SCHEMA_MIGRATION_GUARD_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
