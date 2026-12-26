"""E12 knowledge sedimentation triggers, deduplication and sharing grants."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterable

TOKEN_RE = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]")


class KnowledgeError(ValueError):
    def __init__(self, message: str, code: str = "knowledge_error") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class SedimentationPolicy:
    min_support: int = 2
    duplicate_threshold: float = 0.8
    require_human_confirmation: bool = True

    def __post_init__(self) -> None:
        if int(self.min_support) < 1:
            raise KnowledgeError("min_support must be >= 1", "invalid_policy")
        if not 0.0 <= float(self.duplicate_threshold) <= 1.0:
            raise KnowledgeError("duplicate_threshold must be 0..1", "invalid_policy")


@dataclass(frozen=True)
class SharingGrant:
    grant_id: str
    candidate_id: str
    from_project_id: str
    to_project_id: str
    owner_id: str
    status: str = "active"
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "candidate_id": self.candidate_id,
            "from_project_id": self.from_project_id,
            "to_project_id": self.to_project_id,
            "owner_id": self.owner_id,
            "status": self.status,
            "reason": self.reason,
        }


def _candidate_id(pattern: str) -> str:
    digest = hashlib.sha256(str(pattern).encode("utf-8")).hexdigest()[:12]
    return "knowledge_" + digest


def _refs(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value if str(item).strip()]


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(str(text or "").lower()))


def text_similarity(left: str, right: str) -> float:
    a = tokens(left)
    b = tokens(right)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def trigger_candidates(
    observations: Iterable[dict[str, Any]],
    *,
    policy: SedimentationPolicy | None = None,
    project_id: str = "",
) -> list[dict[str, Any]]:
    """Group repeated patterns; never auto-confirm a knowledge candidate."""
    active_policy = policy or SedimentationPolicy()
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for observation in observations:
        if not isinstance(observation, dict):
            continue
        pattern = str(observation.get("pattern") or observation.get("key") or "").strip()
        kind = str(observation.get("kind") or "pattern").strip()
        if not pattern:
            continue
        grouped.setdefault((kind, pattern), []).append(observation)
    candidates: list[dict[str, Any]] = []
    for (kind, pattern), rows in sorted(grouped.items()):
        sources = []
        evidence = []
        owners = []
        for row in rows:
            sources.extend(_refs(row.get("source_ref") or row.get("source_refs")))
            evidence.extend(_refs(row.get("evidence_refs")))
            owner = str(row.get("owner_id") or "").strip()
            if owner:
                owners.append(owner)
        unique_sources = list(dict.fromkeys(sources))
        if len(unique_sources) < max(1, int(active_policy.min_support)):
            continue
        first = rows[0]
        candidates.append({
            "candidate_id": _candidate_id(f"{kind}:{pattern}"),
            "kind": kind,
            "pattern": pattern,
            "project_id": str(project_id or first.get("project_id") or first.get("workspace_id") or ""),
            "owner_id": owners[0] if owners else str(first.get("owner_id") or ""),
            "text": str(first.get("text") or first.get("summary") or pattern),
            "structured": dict(first.get("structured") or {}),
            "source_refs": unique_sources,
            "evidence_refs": list(dict.fromkeys(evidence)),
            "support": len(rows),
            "status": "candidate",
            "requires_human": bool(active_policy.require_human_confirmation),
            "merged_from": [],
        })
    return candidates


def is_duplicate(left: dict[str, Any], right: dict[str, Any], *, threshold: float = 0.8) -> bool:
    if str(left.get("kind") or "") != str(right.get("kind") or ""):
        return False
    left_structured = left.get("structured") or {}
    right_structured = right.get("structured") or {}
    if left_structured and right_structured:
        if _canonical(left_structured) == _canonical(right_structured):
            return True
    return text_similarity(
        str(left.get("text") or left.get("pattern") or ""),
        str(right.get("text") or right.get("pattern") or ""),
    ) >= float(threshold)


def deduplicate_candidates(
    candidates: Iterable[dict[str, Any]], *, threshold: float = 0.8,
) -> list[dict[str, Any]]:
    """Merge duplicate candidates while preserving evidence and provenance."""
    merged: list[dict[str, Any]] = []
    for candidate in candidates:
        item = dict(candidate)
        target = next((existing for existing in merged if is_duplicate(existing, item, threshold=threshold)), None)
        if target is None:
            item.setdefault("source_refs", [])
            item.setdefault("evidence_refs", [])
            item.setdefault("merged_from", [])
            merged.append(item)
            continue
        target["source_refs"] = list(dict.fromkeys([
            *(target.get("source_refs") or []), *(item.get("source_refs") or []),
        ]))
        target["evidence_refs"] = list(dict.fromkeys([
            *(target.get("evidence_refs") or []), *(item.get("evidence_refs") or []),
        ]))
        target["merged_from"] = list(dict.fromkeys([
            *(target.get("merged_from") or []), str(item.get("candidate_id") or ""),
        ])) if item.get("candidate_id") else list(target.get("merged_from") or [])
        target["support"] = int(target.get("support") or 1) + int(item.get("support") or 1)
    return merged


def confirm_candidate(candidate: dict[str, Any], *, actor_id: str, approved: bool) -> dict[str, Any]:
    owner_id = str(candidate.get("owner_id") or "")
    if owner_id and str(actor_id or "") != owner_id:
        raise KnowledgeError("only the candidate owner can confirm", "owner_required")
    value = dict(candidate)
    value["status"] = "approved" if approved else "rejected"
    value["confirmed_by"] = str(actor_id or "")
    return value


def share_candidate(
    candidate: dict[str, Any], *, actor_id: str, to_project_id: str, reason: str = "",
) -> SharingGrant:
    owner_id = str(candidate.get("owner_id") or "")
    if not owner_id or str(actor_id or "") != owner_id:
        raise KnowledgeError("cross-project sharing requires the owner", "owner_required")
    target = str(to_project_id or "").strip()
    if not target:
        raise KnowledgeError("to_project_id is required", "invalid_sharing_target")
    from_project = str(candidate.get("project_id") or candidate.get("workspace_id") or "")
    if target == from_project:
        raise KnowledgeError("sharing target must differ from source project", "invalid_sharing_target")
    grant_id = "grant_" + hashlib.sha256(
        f"{candidate.get('candidate_id')}:{from_project}:{target}".encode("utf-8"),
    ).hexdigest()[:12]
    return SharingGrant(
        grant_id=grant_id,
        candidate_id=str(candidate.get("candidate_id") or ""),
        from_project_id=from_project,
        to_project_id=target,
        owner_id=owner_id,
        reason=str(reason or ""),
    )


def revoke_grant(grant: SharingGrant | dict[str, Any], *, actor_id: str) -> dict[str, Any]:
    value = grant.as_dict() if isinstance(grant, SharingGrant) else dict(grant)
    if str(actor_id or "") != str(value.get("owner_id") or ""):
        raise KnowledgeError("only the grant owner can revoke", "owner_required")
    value["status"] = "revoked"
    return value


def can_read_candidate(
    candidate: dict[str, Any], *, project_id: str, grants: Iterable[SharingGrant | dict[str, Any]] = (),
) -> bool:
    source = str(candidate.get("project_id") or candidate.get("workspace_id") or "")
    if source == str(project_id or ""):
        return True
    candidate_id = str(candidate.get("candidate_id") or "")
    for grant in grants:
        value = grant.as_dict() if isinstance(grant, SharingGrant) else dict(grant)
        if (
            value.get("status") == "active"
            and str(value.get("candidate_id") or "") == candidate_id
            and str(value.get("to_project_id") or "") == str(project_id or "")
        ):
            return True
    return False


def search_candidates(
    candidates: Iterable[dict[str, Any]],
    *,
    query_text: str = "",
    structured: dict[str, Any] | None = None,
    project_id: str = "",
    grants: Iterable[SharingGrant | dict[str, Any]] = (),
    threshold: float = 0.0,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Combined token-overlap text retrieval and structured equality filtering."""
    wanted = dict(structured or {})
    hits: list[tuple[float, dict[str, Any]]] = []
    for candidate in candidates:
        if project_id and not can_read_candidate(candidate, project_id=project_id, grants=grants):
            continue
        metadata = candidate.get("structured") or {}
        if any(str(metadata.get(key)) != str(value) for key, value in wanted.items()):
            continue
        score = text_similarity(query_text, str(candidate.get("text") or candidate.get("pattern") or ""))
        if query_text and score < float(threshold):
            continue
        hits.append((score, {**candidate, "score": round(score, 4)}))
    hits.sort(key=lambda pair: (-pair[0], str(pair[1].get("candidate_id") or "")))
    return [item for _score, item in hits[:max(1, int(limit))]]
