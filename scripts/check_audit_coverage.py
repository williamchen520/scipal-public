"""Release gate: audit_events must be non-empty and cover required domains."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.db.pg_pool import core_connection  # noqa: E402


CODE_CAPABILITY_REQUIRED_ACTIONS = (
    "code.proposal.created",
    "code.workspace.created",
    "code.derivation.candidate_created",
    "code.derivation.test_attested",
    "code.derivation.frozen",
    "tool.release.draft_created",
    "tool.release.approved",
    "human.approval.issued",
    "human.approval.used",
    "bio_code_author.completed",
)

RUNTIME_GOVERNANCE_REQUIRED_ACTIONS = (
    "tool.release.gate_evaluated",
    "code.parameter_memory.recorded",
    "code.parameter_memory.invalidated",
    "bio.steps.initialized",
    "bio.step.approved",
    "bio.checkpoint.created",
    "bio.run.parameter_stale_warning",
    "human.approval.issued",
    "human.approval.used",
    "human.approval.revoked",
    "human.approval.expired",
    "human.approval.denied",
    "code.parameter_memory.expired",
)


def resolve_required_actions(
    raw: str,
    *,
    code_capability: bool = False,
    runtime_governance: bool = False,
) -> list[str]:
    required = {
        item.strip()
        for item in (raw or "").split(",")
        if item.strip()
    }
    if code_capability:
        required.update(CODE_CAPABILITY_REQUIRED_ACTIONS)
    if runtime_governance:
        required.update(RUNTIME_GOVERNANCE_REQUIRED_ACTIONS)
    return sorted(required)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-rows", type=int, default=1)
    parser.add_argument("--required-domains", default="")
    parser.add_argument("--required-actions", default="")
    parser.add_argument(
        "--require-code-capability",
        action="store_true",
        help="require the Audit Chain v2 code capability event actions",
    )
    parser.add_argument(
        "--require-runtime-governance",
        action="store_true",
        help="require runtime checkpoint / memory / gate audit actions",
    )
    args = parser.parse_args()

    with core_connection() as conn:
        row = conn.execute(
            "SELECT count(*) AS n, count(DISTINCT aggregate_type) AS d, "
            "array_agg(DISTINCT aggregate_type) AS domains FROM public.audit_events"
        ).fetchone()
        action_rows = conn.execute(
            "SELECT DISTINCT action FROM public.audit_events ORDER BY action"
        ).fetchall()
    count = int(row["n"])
    domains = sorted(str(item) for item in (row["domains"] or []) if item)
    required = sorted({item.strip() for item in args.required_domains.split(",") if item.strip()})
    missing = [item for item in required if item not in domains]
    required_actions = resolve_required_actions(
        args.required_actions,
        code_capability=args.require_code_capability,
        runtime_governance=args.require_runtime_governance,
    )
    actions = sorted(str(item["action"]) for item in action_rows if item.get("action"))
    missing_actions = [item for item in required_actions if item not in actions]
    ok = count >= args.min_rows and not missing and not missing_actions
    print(json.dumps({
        "ok": ok, "rows": count, "domains": domains,
        "required": required, "missing": missing,
        "required_actions": required_actions, "missing_actions": missing_actions,
        "min_rows": args.min_rows,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
