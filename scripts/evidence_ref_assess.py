#!/usr/bin/env python3
"""M3b EvidenceRef persistence assessment (read-only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection  # noqa: E402


def main() -> int:
    with core_connection() as conn:
        claims = conn.execute("SELECT count(*) AS n FROM claims.claim_card_evidence").fetchone()["n"]
        proposals = conn.execute("SELECT count(*) AS n FROM lib_ws_default.proposal_evidence").fetchone()["n"]
        legacy = conn.execute("SELECT count(*) AS n FROM public.claim_card_evidence").fetchone()["n"]
        kinds = [
            dict(row)
            for row in conn.execute(
                "SELECT source_kind, count(*) AS n FROM lib_ws_default.proposal_evidence GROUP BY source_kind"
            ).fetchall()
        ]
    result = {
        "schema_version": 1,
        "claim_card_evidence": claims,
        "proposal_evidence": proposals,
        "legacy_public_claim_card_evidence": legacy,
        "proposal_source_kinds": kinds,
        "recommendation": "keep two storage models for now; M3a adapters cover reads; migrate only with a write-through plan",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
