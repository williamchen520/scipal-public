"""Release gate: audit_events must be non-empty and cover required domains."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-rows", type=int, default=1)
    parser.add_argument("--required-domains", default="")
    args = parser.parse_args()

    with core_connection() as conn:
        row = conn.execute(
            "SELECT count(*) AS n, count(DISTINCT aggregate_type) AS d, "
            "array_agg(DISTINCT aggregate_type) AS domains FROM public.audit_events"
        ).fetchone()
    count = int(row["n"])
    domains = sorted(str(item) for item in (row["domains"] or []) if item)
    required = sorted({item.strip() for item in args.required_domains.split(",") if item.strip()})
    missing = [item for item in required if item not in domains]
    ok = count >= args.min_rows and not missing
    print(json.dumps({
        "ok": ok, "rows": count, "domains": domains,
        "required": required, "missing": missing, "min_rows": args.min_rows,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
