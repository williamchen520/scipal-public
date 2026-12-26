"""E7 skill version snapshots, upgrade diffs and execution bindings."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Iterable


class SkillBindingError(ValueError):
    def __init__(self, message: str, code: str = "skill_binding_error") -> None:
        super().__init__(message)
        self.code = code


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _rule(row: dict[str, Any]) -> dict[str, Any]:
    value = row.get("rule")
    if isinstance(value, dict):
        return value
    raw = row.get("rule_json")
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def skill_snapshot(row: dict[str, Any], *, require_approved: bool = True) -> dict[str, Any]:
    """Create the immutable snapshot used by an execution record."""
    skill_id = str(row.get("skill_id") or "").strip()
    version = int(row.get("version") or 0)
    status = str(row.get("status") or "").strip()
    if not skill_id or version < 1:
        raise SkillBindingError("skill_id and version are required", "invalid_skill")
    if require_approved and status != "approved":
        raise SkillBindingError("skill must be approved before execution", "skill_not_approved")
    rule = _rule(row)
    snapshot = {
        "skill_id": skill_id,
        "version": version,
        "tool_id": str(row.get("tool_id") or ""),
        "tool_version": str(row.get("tool_version") or ""),
        "skill_kind": str(row.get("skill_kind") or ""),
        "rule": rule,
        "rule_hash": "sha256:" + hashlib.sha256(_canonical(rule).encode("utf-8")).hexdigest(),
        "source_episode_ids": list(row.get("source_episode_ids") or []),
        "evidence_refs": list(row.get("evidence_refs") or []),
        "status": status,
        "approved_by": str(row.get("approved_by") or ""),
        "approved_at": str(row.get("approved_at") or ""),
    }
    snapshot["snapshot_hash"] = "sha256:" + hashlib.sha256(_canonical(snapshot).encode("utf-8")).hexdigest()
    return snapshot


def skill_rule_diff(previous: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Describe a candidate upgrade without mutating either version."""
    old_rule = _rule(previous)
    new_rule = _rule(candidate)
    keys = sorted(set(old_rule) | set(new_rule))
    return {
        "from_version": int(previous.get("version") or 0),
        "to_version": int(candidate.get("version") or 0),
        "tool_changed": (
            str(previous.get("tool_id") or ""),
            str(candidate.get("tool_id") or ""),
        ),
        "tool_version_changed": (
            str(previous.get("tool_version") or ""),
            str(candidate.get("tool_version") or ""),
        ),
        "added": [key for key in keys if key in new_rule and key not in old_rule],
        "removed": [key for key in keys if key in old_rule and key not in new_rule],
        "changed": [
            key for key in keys
            if key in old_rule and key in new_rule and old_rule[key] != new_rule[key]
        ],
    }


def build_upgrade_proposal(previous: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Return the Proposal→Diff step; confirmation remains a human decision."""
    return {
        "skill_id": str(candidate.get("skill_id") or previous.get("skill_id") or ""),
        "from_version": int(previous.get("version") or 0),
        "to_version": int(candidate.get("version") or 0),
        "status": "pending_confirmation",
        "requires_human": True,
        "diff": skill_rule_diff(previous, candidate),
    }


def resolve_skill_bindings(
    store: Any,
    workspace_id: str,
    refs: Iterable[dict[str, Any]],
    *,
    tool_id: str = "",
    tool_version: str = "",
) -> list[dict[str, Any]]:
    """Resolve explicit skill_id@version refs into approved execution snapshots."""
    bindings: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    for ref in refs or []:
        if not isinstance(ref, dict):
            raise SkillBindingError("skill_refs entries must be objects", "invalid_skill_ref")
        skill_id = str(ref.get("skill_id") or "").strip()
        version = int(ref.get("version") or 0)
        if not skill_id or version < 1:
            raise SkillBindingError("skill_id and version are required", "invalid_skill_ref")
        key = (skill_id, version)
        if key in seen:
            continue
        seen.add(key)
        row = store.get_skill(workspace_id, skill_id, version) if hasattr(store, "get_skill") else None
        if row is None:
            raise SkillBindingError(f"skill not found: {skill_id}@{version}", "skill_not_found")
        if tool_id and str(row.get("tool_id") or "") != tool_id:
            raise SkillBindingError("skill tool_id does not match execution", "skill_tool_mismatch")
        if tool_version and str(row.get("tool_version") or "") not in {"", tool_version}:
            raise SkillBindingError("skill tool_version does not match execution", "skill_tool_mismatch")
        bindings.append(skill_snapshot(row))
    return bindings
