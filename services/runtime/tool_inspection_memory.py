"""ToolInspector memory store: inspection episodes, failure feedback and candidate skills.

This layer stores episodic memory (one inspection run) and procedural memory
(candidate skills distilled from episodes). Memories are candidate/advisory only:
this module never approves or mutates a ToolContract, an arbitration decision, or
a human review. Human approval remains in the existing ToolContract / HumanAction
flows.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path

FAILURE_CAUSES = {
    "extraction_miss",
    "doc_conflict",
    "criticality_misjudged",
    "version_drift",
    "evidence_missing",
    "validation_failure",
    "incident_recurrence",
    "other",
}
EPISODE_STATUSES = {"draft_pending_review", "reviewed", "rejected", "stale", "superseded"}
SKILL_STATUSES = {"candidate", "approved", "rejected", "superseded"}


class InspectionMemoryError(ValueError):
    def __init__(self, message: str, code: str = "inspection_memory_error") -> None:
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "updated_at", "reviewed_at", "approved_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    for key in (
        "draft_json", "rule_json", "source_episode_ids_json",
        "evidence_refs_json", "feedback_evidence_refs_json",
    ):
        if key in value:
            target = key[:-5]
            value[target] = value.pop(key) or ({} if target in {"draft", "rule"} else [])
    return value


def dependency_hash(draft: dict[str, Any]) -> str:
    """Hash the dependencies an inspection output was derived from."""
    inspection = (draft or {}).get("inspection") or {}
    memory = inspection.get("memory") or {}
    episodic = memory.get("episodic") or {}
    raw = {
        "tool_id": str((draft or {}).get("tool_id") or ""),
        "tool_version": str((draft or {}).get("tool_version") or ""),
        "code_digest": str((draft or {}).get("code_digest") or ""),
        "docs_snapshot": (draft or {}).get("docs_snapshot") or {},
        "source_digests": episodic.get("source_digests") or [],
    }
    encoded = json.dumps(raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def validate_failure_cause(cause: str) -> str:
    value = str(cause or "").strip()
    if value and value not in FAILURE_CAUSES:
        raise InspectionMemoryError(f"invalid failure cause: {value}", "invalid_failure_cause")
    return value


def is_episode_stale(episode: dict[str, Any], current_dependency_hash: str) -> bool:
    return str(episode.get("dependency_hash") or "") != str(current_dependency_hash or "")


def validate_skill_source_episodes(
    source_episode_ids: list[str],
    rows: list[dict[str, Any]],
    *,
    workspace_id: str,
    tool_id: str,
    tool_version: str,
) -> None:
    """Require real, rejected, same-tool episodes as skill provenance."""
    found = {
        str(row.get("episode_id") or ""): row
        for row in rows or []
        if isinstance(row, dict)
    }
    missing = [episode_id for episode_id in source_episode_ids if episode_id not in found]
    if missing:
        raise InspectionMemoryError(
            f"source episodes not found: {', '.join(missing)}",
            "source_episode_not_found",
        )
    for episode_id in source_episode_ids:
        row = found[episode_id]
        if str(row.get("workspace_id") or workspace_id) != workspace_id:
            raise InspectionMemoryError(
                f"source episode workspace mismatch: {episode_id}",
                "source_episode_workspace_mismatch",
            )
        if str(row.get("tool_id") or "") != tool_id:
            raise InspectionMemoryError(
                f"source episode tool mismatch: {episode_id}",
                "source_episode_tool_mismatch",
            )
        if tool_version and str(row.get("tool_version") or "") != tool_version:
            raise InspectionMemoryError(
                f"source episode version mismatch: {episode_id}",
                "source_episode_version_mismatch",
            )
        if str(row.get("status") or "") != "rejected":
            raise InspectionMemoryError(
                f"source episode is not rejected: {episode_id}",
                "source_episode_not_rejected",
            )


class ToolInspectionMemoryStore:
    def get_episode(self, workspace_id: str, episode_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_tool_inspection_episodes "
                "WHERE workspace_id=%s AND episode_id=%s",
                (workspace_id, episode_id),
            ).fetchone()
        return _row(row)

    def list_episodes(
        self, workspace_id: str, *, tool_id: str = "", status: str = "",
    ) -> list[dict[str, Any]]:
        clauses = ["workspace_id=%s"]
        params: list[Any] = [workspace_id]
        if tool_id:
            clauses.append("tool_id=%s")
            params.append(tool_id)
        if status:
            clauses.append("status=%s")
            params.append(status)
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_tool_inspection_episodes WHERE "
                + " AND ".join(clauses)
                + " ORDER BY created_at DESC",
                tuple(params),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def record_episode(self, workspace_id: str, actor: str, draft: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(draft, dict):
            raise InspectionMemoryError("inspection draft must be an object", "invalid_episode")
        tool_id = str(draft.get("tool_id") or "").strip()
        tool_version = str(draft.get("tool_version") or "").strip()
        code_digest = str(draft.get("code_digest") or "").strip()
        memory = (draft.get("inspection") or {}).get("memory") or {}
        episodic = memory.get("episodic") or {}
        episode_id = str(episodic.get("episode_id") or "").strip()
        if not tool_id or not tool_version or not code_digest or not episode_id:
            raise InspectionMemoryError(
                "draft requires tool_id, tool_version, code_digest and inspection.memory.episodic.episode_id",
                "invalid_episode",
            )
        dep_hash = dependency_hash(draft)
        payload = json.dumps(draft, ensure_ascii=False, default=str)
        with core_connection() as pg:
            set_search_path(pg, "public")
            # New dependency hashes stale older episodes for the same tool/version.
            pg.execute(
                "UPDATE bio_tool_inspection_episodes SET status='stale', updated_at=now() "
                "WHERE workspace_id=%s AND tool_id=%s AND tool_version=%s "
                "AND dependency_hash<>%s AND status IN ('draft_pending_review','reviewed')",
                (workspace_id, tool_id, tool_version, dep_hash),
            )
            row = pg.execute(
                "INSERT INTO bio_tool_inspection_episodes "
                "(workspace_id,episode_id,tool_id,tool_version,code_digest,dependency_hash,status,draft_json,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,'draft_pending_review',%s::jsonb,%s) "
                "ON CONFLICT (workspace_id,episode_id) DO NOTHING RETURNING *",
                (workspace_id, episode_id, tool_id, tool_version, code_digest, dep_hash, payload, actor),
            ).fetchone()
            pg.commit()
        if row is None:
            return self.get_episode(workspace_id, episode_id) or {}
        return _row(row) or {}

    def record_feedback(
        self,
        workspace_id: str,
        actor: str,
        episode_id: str,
        *,
        outcome: str,
        cause: str = "",
        detail: str = "",
        evidence_refs: list[Any] | None = None,
    ) -> dict[str, Any]:
        outcome = str(outcome or "").strip()
        if outcome not in {"accepted", "rejected"}:
            raise InspectionMemoryError("outcome must be accepted or rejected", "invalid_outcome")
        cause = validate_failure_cause(cause)
        if outcome == "rejected" and not cause:
            raise InspectionMemoryError("cause is required for rejected feedback", "invalid_failure_cause")
        refs = evidence_refs or []
        if not isinstance(refs, list):
            raise InspectionMemoryError("evidence_refs must be a list", "invalid_feedback")
        status = "reviewed" if outcome == "accepted" else "rejected"
        with core_connection() as pg:
            set_search_path(pg, "public")
            current = pg.execute(
                "SELECT * FROM bio_tool_inspection_episodes "
                "WHERE workspace_id=%s AND episode_id=%s",
                (workspace_id, episode_id),
            ).fetchone()
            if current is None:
                raise InspectionMemoryError(f"episode not found: {episode_id}", "episode_not_found")
            if str(dict(current).get("status") or "") != "draft_pending_review":
                raise InspectionMemoryError(
                    f"feedback is only allowed for draft_pending_review episode: {episode_id}",
                    "invalid_episode_status",
                )
            row = pg.execute(
                "UPDATE bio_tool_inspection_episodes SET status=%s, failure_cause=%s, "
                "failure_detail=%s, feedback_evidence_refs_json=%s::jsonb, reviewed_by=%s, "
                "reviewed_at=now(), updated_at=now() "
                "WHERE workspace_id=%s AND episode_id=%s RETURNING *",
                (
                    status, cause, str(detail or ""),
                    json.dumps(refs, ensure_ascii=False, default=str),
                    actor, workspace_id, episode_id,
                ),
            ).fetchone()
            pg.commit()
        return _row(row) or {}

    def list_skills(
        self, workspace_id: str, *, tool_id: str = "", status: str = "",
    ) -> list[dict[str, Any]]:
        clauses = ["workspace_id=%s"]
        params: list[Any] = [workspace_id]
        if tool_id:
            clauses.append("tool_id=%s")
            params.append(tool_id)
        if status:
            clauses.append("status=%s")
            params.append(status)
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_tool_inspection_skills WHERE "
                + " AND ".join(clauses)
                + " ORDER BY created_at DESC",
                tuple(params),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def get_skill(self, workspace_id: str, skill_id: str, version: int) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_tool_inspection_skills "
                "WHERE workspace_id=%s AND skill_id=%s AND version=%s",
                (workspace_id, str(skill_id), int(version)),
            ).fetchone()
        return _row(row) if row else None

    def consolidate_candidates(
        self, workspace_id: str, actor: str, *, tool_id: str = "", min_support: int = 1,
    ) -> list[dict[str, Any]]:
        """Distill candidate checks from rejected episodes without approving them."""
        from services.runtime.inspection_memory_consolidation import distill_candidate_skills

        episodes = self.list_episodes(workspace_id, tool_id=tool_id)
        candidates = distill_candidate_skills(episodes, min_support=min_support)
        existing = {
            (str(row.get("skill_id") or ""), json.dumps(row.get("rule") or {}, ensure_ascii=False, sort_keys=True))
            for row in self.list_skills(workspace_id, tool_id=tool_id)
            if row.get("status") in {"candidate", "approved"}
        }
        proposed: list[dict[str, Any]] = []
        for candidate in candidates:
            key = (candidate["skill_id"], json.dumps(candidate["rule"], ensure_ascii=False, sort_keys=True))
            if key in existing:
                continue
            proposed.append(self.propose_skill(workspace_id, actor, candidate))
        return proposed

    def propose_skill(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise InspectionMemoryError("skill payload must be an object", "invalid_skill")
        tool_id = str(payload.get("tool_id") or "").strip()
        skill_kind = str(payload.get("skill_kind") or "").strip()
        rule = payload.get("rule")
        raw_source_episode_ids = payload.get("source_episode_ids") or []
        evidence_refs = payload.get("evidence_refs") or []
        if not tool_id or not skill_kind:
            raise InspectionMemoryError("tool_id and skill_kind are required", "invalid_skill")
        if not isinstance(rule, dict) or not rule:
            raise InspectionMemoryError("rule must be a non-empty object", "invalid_skill")
        if not isinstance(raw_source_episode_ids, list) or not raw_source_episode_ids:
            raise InspectionMemoryError("source_episode_ids must be a non-empty list", "invalid_skill")
        source_episode_ids = [str(item).strip() for item in raw_source_episode_ids if str(item).strip()]
        if not source_episode_ids or len(set(source_episode_ids)) != len(source_episode_ids):
            raise InspectionMemoryError("source_episode_ids must be unique non-empty ids", "invalid_skill")
        if not isinstance(evidence_refs, list):
            raise InspectionMemoryError("evidence_refs must be a list", "invalid_skill")
        tool_version = str(payload.get("tool_version") or "").strip()
        skill_id = str(payload.get("skill_id") or ("skill_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            source_rows = pg.execute(
                "SELECT workspace_id, episode_id, tool_id, tool_version, status "
                "FROM bio_tool_inspection_episodes "
                "WHERE workspace_id=%s AND episode_id = ANY(%s)",
                (workspace_id, source_episode_ids),
            ).fetchall()
            validate_skill_source_episodes(
                source_episode_ids,
                [dict(row) for row in source_rows],
                workspace_id=workspace_id,
                tool_id=tool_id,
                tool_version=tool_version,
            )
            current = pg.execute(
                "SELECT COALESCE(MAX(version), 0) AS max_version "
                "FROM bio_tool_inspection_skills WHERE workspace_id=%s AND skill_id=%s",
                (workspace_id, skill_id),
            ).fetchone()
            next_version = int((dict(current).get("max_version") if current else 0) or 0) + 1
            row = pg.execute(
                "INSERT INTO bio_tool_inspection_skills "
                "(workspace_id,skill_id,version,tool_id,tool_version,skill_kind,rule_json,"
                "source_episode_ids_json,evidence_refs_json,status,proposed_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,'candidate',%s) "
                "ON CONFLICT (workspace_id, skill_id, version) DO NOTHING RETURNING *",
                (
                    workspace_id, skill_id, next_version, tool_id,
                    tool_version, skill_kind,
                    json.dumps(rule, ensure_ascii=False, default=str),
                    json.dumps(source_episode_ids, ensure_ascii=False, default=str),
                    json.dumps(evidence_refs, ensure_ascii=False, default=str),
                    actor,
                ),
            ).fetchone()
            pg.commit()
        if row is None:
            with core_connection() as pg:
                set_search_path(pg, "public")
                row = pg.execute(
                    "SELECT * FROM bio_tool_inspection_skills "
                    "WHERE workspace_id=%s AND skill_id=%s AND version=%s",
                    (workspace_id, skill_id, next_version),
                ).fetchone()
        return _row(row) or {}

    def review_skill(
        self,
        workspace_id: str,
        actor: str,
        skill_id: str,
        version: int,
        *,
        decision: str,
        reason: str = "",
    ) -> dict[str, Any]:
        decision = str(decision or "").strip()
        if decision not in {"approved", "rejected"}:
            raise InspectionMemoryError("decision must be approved or rejected", "invalid_decision")
        with core_connection() as pg:
            set_search_path(pg, "public")
            current = pg.execute(
                "SELECT * FROM bio_tool_inspection_skills "
                "WHERE workspace_id=%s AND skill_id=%s AND version=%s",
                (workspace_id, skill_id, int(version)),
            ).fetchone()
            if current is None:
                raise InspectionMemoryError(f"skill not found: {skill_id}@{version}", "skill_not_found")
            current_dict = dict(current)
            if current_dict.get("status") != "candidate":
                raise InspectionMemoryError("only candidate skill can be reviewed", "invalid_skill_status")
            if decision == "approved":
                row = pg.execute(
                    "UPDATE bio_tool_inspection_skills SET status='approved', reviewed_by=%s, "
                    "reviewed_at=now(), approved_by=%s, approved_at=now(), review_reason=%s, "
                    "updated_at=now() WHERE workspace_id=%s AND skill_id=%s AND version=%s "
                    "AND status='candidate' RETURNING *",
                    (actor, actor, str(reason or ""), workspace_id, skill_id, int(version)),
                ).fetchone()
            else:
                row = pg.execute(
                    "UPDATE bio_tool_inspection_skills SET status='rejected', reviewed_by=%s, "
                    "reviewed_at=now(), review_reason=%s, updated_at=now() "
                    "WHERE workspace_id=%s AND skill_id=%s AND version=%s "
                    "AND status='candidate' RETURNING *",
                    (actor, str(reason or ""), workspace_id, skill_id, int(version)),
                ).fetchone()
            pg.commit()
        return _row(row) or {}
