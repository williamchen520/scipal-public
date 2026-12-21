"""Stage III offline consolidation and replay metrics for BioContextPack.

Outputs are candidates only. Nothing here writes authority or activates a
playbook/context strategy without human approval.
"""
from __future__ import annotations

from typing import Any

from services.runtime.bio_context import ContextPackError
from services.runtime.canonical_json import sha256_hex

SUCCESS_OUTCOMES = frozenset({"accepted", "reviewed", "succeeded", "approved", "completed"})
FAILURE_OUTCOMES = frozenset({"rejected", "failed", "incident", "stale"})


def _outcome(episode: dict[str, Any]) -> str:
    return str(episode.get("outcome") or episode.get("status") or "").strip().lower()


def cluster_episodes(
    episodes: list[dict[str, Any]], *, min_successes: int = 2,
) -> list[dict[str, Any]]:
    """Cluster successful episodes into candidate playbooks."""
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for episode in episodes:
        if not isinstance(episode, dict):
            continue
        key = (
            str(episode.get("tool_id") or ""),
            str(episode.get("tool_version") or ""),
            str(episode.get("code_digest") or ""),
        )
        if not key[0] or not key[1] or not episode.get("episode_id"):
            continue
        groups.setdefault(key, []).append(episode)
    playbooks: list[dict[str, Any]] = []
    for (tool_id, tool_version, code_digest), items in groups.items():
        successes = sorted(
            str(item["episode_id"]) for item in items if _outcome(item) in SUCCESS_OUTCOMES
        )
        failures = sorted(
            str(item["episode_id"]) for item in items if _outcome(item) in FAILURE_OUTCOMES
        )
        if len(successes) < max(1, int(min_successes)):
            continue
        digest = sha256_hex({
            "tool_id": tool_id, "tool_version": tool_version,
            "code_digest": code_digest, "successes": successes,
        })
        playbooks.append({
            "playbook_id": "playbook:" + digest[:16],
            "tool_id": tool_id,
            "tool_version": tool_version,
            "code_digest": code_digest,
            "source_episodes": successes,
            "failure_episodes": failures,
            "success_count": len(successes),
            "failure_count": len(failures),
            "status": "candidate",
            "requires_human_approval": True,
        })
    playbooks.sort(key=lambda item: item["playbook_id"])
    return playbooks


def replay_context_policy(
    packs: list[dict[str, Any]],
    *,
    stage: str,
    budgets: tuple[int, ...] = (1000, 2000, 3000),
    expected_types: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Evaluate stage policy budgets against historical context packs."""
    from services.runtime.bio_context_policies import apply_stage_policy

    rows: list[dict[str, Any]] = []
    for budget in sorted({max(1, int(item)) for item in budgets}):
        valid = 0
        errors: list[str] = []
        tokens: list[int] = []
        evidence_counts: list[int] = []
        coverage: list[float] = []
        for pack in packs:
            try:
                selected = apply_stage_policy(pack, stage=stage, token_budget=budget)
            except ContextPackError as exc:
                errors.append(str(exc))
                continue
            valid += 1
            tokens.append(int(selected.get("tokens_used") or 0))
            evidence_counts.append(len(selected.get("evidence_refs") or []))
            if expected_types:
                present = {str(node.get("type") or "") for node in selected.get("nodes") or []}
                coverage.append(sum(1 for name in expected_types if name in present) / len(expected_types))
        total = len(packs)
        rows.append({
            "stage": stage,
            "budget": budget,
            "cases": total,
            "valid": valid,
            "valid_rate": (valid / total) if total else 0.0,
            "avg_tokens_used": (sum(tokens) / len(tokens)) if tokens else 0.0,
            "avg_evidence_refs": (sum(evidence_counts) / len(evidence_counts)) if evidence_counts else 0.0,
            "expected_type_coverage": (sum(coverage) / len(coverage)) if coverage else 0.0,
            "errors": errors[:5],
        })
    return {
        "status": "candidate",
        "requires_human_approval": True,
        "stage": stage,
        "results": rows,
    }
