"""PostgreSQL persistence for independent arbitration (Phase B)."""
from __future__ import annotations

import json
import uuid
from contextlib import nullcontext
from typing import Any

from services.arbitration.contracts import (
    ArbitrationCase,
    ArbitrationFeedback,
    ArbitrationPolicy,
    ArbitrationSubject,
    EvidencePosition,
)
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.evidence.ref import EvidenceRef
from services.governance.audit import append_audit, new_event


def _ref_to_json(ref: EvidenceRef) -> dict[str, Any]:
    return ref.to_tree()


def _ref_from_json(data: dict[str, Any]) -> EvidenceRef:
    return EvidenceRef(
        source_kind=str(data.get("source_kind") or "literature"),
        document_id=str(data.get("document_id") or ""),
        node_id=str(data.get("node_id") or ""),
        quote=str(data.get("quote") or ""),
        anchor=dict(data.get("anchor") or {}),
        section_path=tuple(str(item) for item in (data.get("section_path") or [])),
        source_marker=dict(data.get("source_marker") or {}),
        relation=str(data.get("relation") or ""),
        strength=float(data["strength"]) if data.get("strength") is not None else None,
        tree_hash=str(data.get("tree_hash") or ""),
    )


class PostgresArbitrationStore:
    """Minimal store; state transitions remain in the engine."""

    @staticmethod
    def _ctx(conn):
        return nullcontext(conn) if conn is not None else core_connection()

    def transaction(self):
        """One core transaction for case + positions + event + state."""
        return core_connection()

    def create_case(self, case: ArbitrationCase, *, conn=None) -> ArbitrationCase:
        case_id = case.case_id or f"case_{uuid.uuid4().hex[:16]}"
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            pg.execute(
                "INSERT INTO arbitration.cases "
                "(case_id, subject_type, subject_id, workspace_id, policy_id, state, opened_by, created_at, updated_at) "
                "VALUES (%s,%s,%s,%s,%s,'pending',%s,COALESCE(%s::timestamptz, now()),now()) "
                "ON CONFLICT (case_id) DO NOTHING",
                (
                    case_id,
                    case.subject.subject_type,
                    case.subject.subject_id,
                    case.subject.workspace_id,
                    case.policy.policy_id,
                    case.opened_by,
                    case.opened_at or None,
                ),
            )
            append_audit(pg, new_event(
                workspace_id=str(case.subject.workspace_id or "ws_default"),
                aggregate_type="arbitration_case", aggregate_id=case_id,
                action="case_created", result="succeeded", actor_id=str(case.opened_by or "system"),
                after={"state": "pending", "subject_type": case.subject.subject_type,
                       "subject_id": case.subject.subject_id},
            ))
        return self.get_case(case_id, conn=conn) or case

    def add_position(self, case_id: str, position: EvidencePosition, *, conn=None) -> None:
        position_id = position.position_id or f"pos_{uuid.uuid4().hex[:16]}"
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            pg.execute(
                "INSERT INTO arbitration.positions "
                "(position_id, case_id, agent_id, agent_version, stance, evidence_refs, rationale, confidence) "
                "VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s) "
                "ON CONFLICT (position_id) DO NOTHING",
                (
                    position_id,
                    case_id,
                    position.agent_id,
                    position.agent_version,
                    position.stance,
                    json.dumps([_ref_to_json(ref) for ref in position.evidence_refs], ensure_ascii=False),
                    position.rationale,
                    position.confidence,
                ),
            )

    def append_event(
        self,
        case_id: str,
        action: str,
        *,
        actor: str = "",
        payload: dict[str, Any] | None = None,
        event_id: str = "",
        legacy_source: str = "",
        created_at: str = "",
        conn=None,
    ) -> str:
        event_id = event_id or f"evt_{uuid.uuid4().hex[:16]}"
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            case = pg.execute(
                "SELECT workspace_id FROM arbitration.cases WHERE case_id=%s", (case_id,)
            ).fetchone()
            pg.execute(
                "INSERT INTO arbitration.events "
                "(event_id, case_id, action, actor, payload_json, legacy_source, created_at) "
                "VALUES (%s,%s,%s,%s,%s::jsonb,%s,COALESCE(%s::timestamptz, now())) "
                "ON CONFLICT (event_id) DO NOTHING",
                (
                    event_id,
                    case_id,
                    action,
                    actor,
                    json.dumps(payload or {}, ensure_ascii=False),
                    legacy_source or None,
                    created_at or None,
                ),
            )
            if case is not None:
                append_audit(pg, new_event(
                    workspace_id=str(case["workspace_id"] or "ws_default"),
                    aggregate_type="arbitration_case", aggregate_id=case_id,
                    action=str(action), result="succeeded",
                    actor_id=str(actor or "system"),
                    after={"event_id": event_id},
                ))
        return event_id

    def append_precedent_audit(
        self,
        *,
        workspace_id: str,
        subject_type: str,
        subject_id: str,
        query: str = "",
        case_ids: list[str] | None = None,
        actor: str = "system",
    ) -> None:
        """Audit a read-only precedent lookup in the unified audit chain."""
        workspace_id = str(workspace_id or "").strip()
        if not workspace_id:
            raise ValueError("workspace_id is required for precedent audit")
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="arbitration_precedent_query",
                aggregate_id=f"{subject_type}:{subject_id}",
                action="precedent_query",
                result="succeeded",
                actor_id=str(actor or "system"),
                after={"query": query, "case_ids": list(case_ids or [])},
            ))
            pg.commit()

    def update_state(self, case_id: str, state: str, *, conn=None) -> None:
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            pg.execute(
                "UPDATE arbitration.cases SET state=%s, updated_at=now() WHERE case_id=%s",
                (state, case_id),
            )

    def state(self, case_id: str, *, conn=None) -> str | None:
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            row = pg.execute(
                "SELECT state FROM arbitration.cases WHERE case_id=%s",
                (case_id,),
            ).fetchone()
        return str(row["state"]) if row else None

    def get_case(self, case_id: str, *, conn=None) -> ArbitrationCase | None:
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            row = pg.execute(
                "SELECT case_id, subject_type, subject_id, workspace_id, policy_id, state, opened_by, created_at "
                "FROM arbitration.cases WHERE case_id=%s",
                (case_id,),
            ).fetchone()
            if not row:
                return None
            positions = pg.execute(
                "SELECT position_id, agent_id, agent_version, stance, evidence_refs, rationale, confidence "
                "FROM arbitration.positions WHERE case_id=%s ORDER BY created_at, position_id",
                (case_id,),
            ).fetchall()
        parsed = tuple(
            EvidencePosition(
                position_id=str(item["position_id"]),
                agent_id=str(item["agent_id"]),
                agent_version=str(item["agent_version"] or ""),
                stance=str(item["stance"]),
                evidence_refs=tuple(_ref_from_json(ref) for ref in (item["evidence_refs"] or [])),
                rationale=str(item["rationale"] or ""),
                confidence=float(item["confidence"]) if item["confidence"] is not None else None,
            )
            for item in positions
        )
        return ArbitrationCase(
            case_id=str(row["case_id"]),
            subject=ArbitrationSubject(
                subject_type=str(row["subject_type"]),
                subject_id=str(row["subject_id"]),
                workspace_id=str(row["workspace_id"] or ""),
            ),
            policy=ArbitrationPolicy(policy_id=str(row["policy_id"] or "default")),
            positions=parsed,
            opened_by=str(row["opened_by"] or ""),
            opened_at=str(row["created_at"]),
        )

    def list_cases(
        self,
        subject_type: str = "",
        subject_id: str = "",
        *,
        workspace_id: str = "",
    ) -> list[ArbitrationCase]:
        clauses = []
        params: list[Any] = []
        if workspace_id:
            clauses.append("workspace_id=%s")
            params.append(workspace_id)
        if subject_type:
            clauses.append("subject_type=%s")
            params.append(subject_type)
        if subject_id:
            clauses.append("subject_id=%s")
            params.append(subject_id)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            rows = pg.execute(
                "SELECT case_id,subject_type,subject_id,workspace_id,policy_id,state,opened_by,created_at "
                "FROM arbitration.cases" + where + " ORDER BY created_at DESC LIMIT 500",
                tuple(params),
            ).fetchall()
            positions_by_case: dict[str, list] = {}
            ids = [str(row["case_id"]) for row in rows]
            if ids:
                for item in pg.execute(
                    "SELECT case_id,position_id,agent_id,agent_version,stance,evidence_refs,rationale,confidence "
                    "FROM arbitration.positions WHERE case_id = ANY(%s) ORDER BY created_at, position_id",
                    (ids,),
                ).fetchall():
                    positions_by_case.setdefault(str(item["case_id"]), []).append(item)
        result = []
        for row in rows:
            positions = tuple(
                EvidencePosition(
                    position_id=str(item["position_id"]),
                    agent_id=str(item["agent_id"]),
                    agent_version=str(item["agent_version"] or ""),
                    stance=str(item["stance"]),
                    evidence_refs=tuple(_ref_from_json(ref) for ref in (item["evidence_refs"] or [])),
                    rationale=str(item["rationale"] or ""),
                    confidence=float(item["confidence"]) if item["confidence"] is not None else None,
                )
                for item in positions_by_case.get(str(row["case_id"]), [])
            )
            result.append(ArbitrationCase(
                case_id=str(row["case_id"]),
                subject=ArbitrationSubject(
                    subject_type=str(row["subject_type"]),
                    subject_id=str(row["subject_id"]),
                    workspace_id=str(row["workspace_id"] or ""),
                ),
                policy=ArbitrationPolicy(policy_id=str(row["policy_id"] or "default")),
                positions=positions,
                opened_by=str(row["opened_by"] or ""),
                opened_at=str(row["created_at"]),
            ))
        return result

    def states(self, case_ids: list[str]) -> dict[str, str]:
        if not case_ids:
            return {}
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            rows = pg.execute(
                "SELECT case_id,state FROM arbitration.cases WHERE case_id = ANY(%s)",
                (case_ids,),
            ).fetchall()
        return {str(row["case_id"]): str(row["state"] or "none") for row in rows}

    def events(self, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            rows = pg.execute(
                "SELECT event_id, action, actor, payload_json, legacy_source, created_at "
                "FROM arbitration.events WHERE case_id=%s ORDER BY created_at, event_id LIMIT 1000",
                (case_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def add_feedback(self, feedback: ArbitrationFeedback, *, conn=None) -> None:
        with self._ctx(conn) as pg:
            set_search_path(pg, "arbitration")
            pg.execute(
                "INSERT INTO arbitration.feedbacks "
                "(feedback_id, case_id, target_agent_id, target_step, parameter, "
                "current_value, suggested_value, bounds, reason, evidence_refs, "
                "confidence, requires_human, status, cause) "
                "VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s::jsonb,%s,%s,%s,%s) "
                "ON CONFLICT (feedback_id) DO UPDATE SET "
                "status=EXCLUDED.status, reason=EXCLUDED.reason, "
                "suggested_value=EXCLUDED.suggested_value, bounds=EXCLUDED.bounds, "
                "cause=EXCLUDED.cause",
                (
                    feedback.feedback_id,
                    feedback.case_id,
                    feedback.target_agent_id,
                    feedback.target_step,
                    feedback.parameter,
                    json.dumps(feedback.current_value, ensure_ascii=False) if feedback.current_value is not None else None,
                    json.dumps(feedback.suggested_value, ensure_ascii=False) if feedback.suggested_value is not None else None,
                    json.dumps(list(feedback.bounds), ensure_ascii=False) if feedback.bounds is not None else None,
                    feedback.reason,
                    json.dumps([_ref_to_json(ref) for ref in feedback.evidence_refs], ensure_ascii=False),
                    feedback.confidence,
                    bool(feedback.requires_human),
                    feedback.status,
                    feedback.cause,
                ),
            )
            if conn is None:
                pg.commit()

    def get_feedback(self, feedback_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            row = pg.execute(
                "SELECT * FROM arbitration.feedbacks WHERE feedback_id=%s", (feedback_id,)
            ).fetchone()
        return dict(row) if row else None

    def list_feedbacks(self, case_id: str, status: str = "") -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            if status:
                rows = pg.execute(
                    "SELECT * FROM arbitration.feedbacks WHERE case_id=%s AND status=%s "
                    "ORDER BY created_at, feedback_id",
                    (case_id, status),
                ).fetchall()
            else:
                rows = pg.execute(
                    "SELECT * FROM arbitration.feedbacks WHERE case_id=%s "
                    "ORDER BY created_at, feedback_id",
                    (case_id,),
                ).fetchall()
        return [dict(row) for row in rows]

    def mark_feedback(self, feedback_id: str, status: str) -> dict[str, Any] | None:
        if status not in {"pending", "applied", "rejected", "superseded"}:
            raise ValueError(f"invalid feedback status: {status!r}")
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            row = pg.execute(
                "UPDATE arbitration.feedbacks SET status=%s, "
                "applied_at=CASE WHEN %s='applied' THEN now() ELSE applied_at END "
                "WHERE feedback_id=%s RETURNING *",
                (status, status, feedback_id),
            ).fetchone()
            pg.commit()
        return dict(row) if row else None
