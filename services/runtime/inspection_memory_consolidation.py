"""M3 offline consolidation and replay metrics for inspection memory.

This module is pure/read-only: it distills candidate checks from rejected
inspection episodes and computes domain replay metrics. It never approves a
skill or mutates a ToolContract; persistence/approval stays in the existing
human-gated store flow.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

FAILURE_CHECK_BY_CAUSE = {
    "extraction_miss": "add a regression extraction case for this tool",
    "doc_conflict": "require human resolution of conflicting documentation defaults",
    "criticality_misjudged": "recompute criticality from evidence and explicit hints",
    "version_drift": "re-inspect after code/version/docs change",
    "evidence_missing": "collect official documentation evidence before approval",
    "validation_failure": "add validation replay sample for the failing parameter",
    "incident_recurrence": "add incident replay check and repair reference",
    "other": "review the inspection draft and evidence manually",
}


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def distill_candidate_skills(episodes: list[dict[str, Any]], *, min_support: int = 1) -> list[dict[str, Any]]:
    """Group rejected episodes by tool/version/failure cause into candidate skills."""
    if min_support < 1:
        raise ValueError("min_support must be >= 1")
    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    for episode in episodes or []:
        if not isinstance(episode, dict):
            continue
        # Only rejected episodes are failure evidence. Reviewed/stale/draft
        # episodes must not be distilled into candidate skills.
        if str(episode.get("status") or "").strip() != "rejected":
            continue
        cause = str(episode.get("failure_cause") or "").strip()
        if not cause:
            continue
        tool_id = str(episode.get("tool_id") or "").strip()
        tool_version = str(episode.get("tool_version") or "").strip()
        if not tool_id:
            continue
        key = (tool_id, tool_version, cause)
        bucket = groups.setdefault(key, {
            "source_episode_ids": set(),
            "evidence_refs": [],
        })
        episode_id = str(episode.get("episode_id") or "").strip()
        if episode_id:
            bucket["source_episode_ids"].add(episode_id)
        refs = episode.get("feedback_evidence_refs") or episode.get("evidence_refs") or []
        if isinstance(refs, list):
            for ref in refs:
                if ref not in bucket["evidence_refs"]:
                    bucket["evidence_refs"].append(ref)
    candidates: list[dict[str, Any]] = []
    for (tool_id, tool_version, cause), bucket in sorted(groups.items()):
        source_ids = sorted(bucket["source_episode_ids"])
        if len(source_ids) < min_support:
            continue
        rule = {
            "kind": "failure_cause_check",
            "failure_cause": cause,
            "recommended_check": FAILURE_CHECK_BY_CAUSE.get(cause, FAILURE_CHECK_BY_CAUSE["other"]),
        }
        raw = f"{tool_id}:{tool_version}:{cause}:{_canonical(rule)}".encode("utf-8")
        candidates.append({
            "skill_id": "skill_cons_" + hashlib.sha1(raw).hexdigest()[:16],
            "tool_id": tool_id,
            "tool_version": tool_version,
            "skill_kind": "failure_cause_check",
            "rule": rule,
            "source_episode_ids": source_ids,
            "evidence_refs": bucket["evidence_refs"],
            "status": "candidate",
        })
    return candidates


def replay_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute replay metrics (no PEMS): critical-param and gate/acceptance quality."""
    expected_total = predicted_total = matched = 0
    gate_cases = false_gate = 0
    accepted = rejected = 0
    stability_cases = stable_cases = 0
    for record in records or []:
        if not isinstance(record, dict):
            continue
        expected = set(record.get("expected_critical_parameters") or [])
        predicted = set(record.get("predicted_critical_parameters") or [])
        expected_total += len(expected)
        predicted_total += len(predicted)
        matched += len(expected & predicted)
        if "expected_gate" in record:
            gate_cases += 1
            if record.get("expected_gate") is False and record.get("predicted_gate") is True:
                false_gate += 1
        decision = str(record.get("human_decision") or "").strip()
        if decision == "accepted":
            accepted += 1
        elif decision == "rejected":
            rejected += 1
        if "regression_stable" in record and record.get("regression_stable") is not None:
            stability_cases += 1
            if record.get("regression_stable") is True:
                stable_cases += 1
    return {
        "record_count": len(records or []),
        "critical_parameter_recall": round(matched / expected_total, 4) if expected_total else None,
        "critical_parameter_precision": round(matched / predicted_total, 4) if predicted_total else None,
        "gate_false_positive_rate": round(false_gate / gate_cases, 4) if gate_cases else None,
        "human_acceptance_rate": round(accepted / (accepted + rejected), 4) if (accepted + rejected) else None,
        "regression_stability": round(stable_cases / stability_cases, 4) if stability_cases else None,
    }
