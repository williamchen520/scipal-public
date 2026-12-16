"""M3.3 read-only arbitration precedent lookup.

Precedents are advisory context for a human arbiter. They are never evidence
positions and must never mutate case state, policy, or decision.
"""
from __future__ import annotations

import re
from typing import Any

from services.arbitration.contracts import ArbitrationCase

RESOLVED_STATES = {"accepted_main", "accepted_side", "rejected_rerun", "disputed"}


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", str(value).lower()))


def find_precedents(
    cases: list[ArbitrationCase],
    *,
    subject_type: str,
    subject_id: str,
    query: str = "",
    limit: int = 5,
    states: dict[str, str] | None = None,
    workspace_id: str = "",
) -> list[dict[str, Any]]:
    """Return similar resolved cases, excluding the current subject."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    query_tokens = _tokens(query or subject_id)
    results = []
    for case in cases or []:
        if not isinstance(case, ArbitrationCase):
            continue
        if workspace_id and case.subject.workspace_id != workspace_id:
            continue
        if case.subject.subject_type != subject_type or case.subject.subject_id == subject_id:
            continue
        state = (states or {}).get(case.case_id, "")
        if states is not None and state not in RESOLVED_STATES:
            continue
        text = " ".join(
            [case.subject.subject_id, case.policy.policy_id]
            + [position.rationale for position in case.positions]
        )
        score = len(_tokens(text) & query_tokens) / len(query_tokens) if query_tokens else 0.0
        results.append({
            "case_id": case.case_id,
            "subject_type": case.subject.subject_type,
            "subject_id": case.subject.subject_id,
            "policy_id": case.policy.policy_id,
            "state": state,
            "score": round(score, 4),
            "advisory": True,
        })
    results.sort(key=lambda item: (-item["score"], item["case_id"]))
    return results[:limit]
