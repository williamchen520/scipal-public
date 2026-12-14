"""PostgreSQL-primary claim card writes (Phase 2, opt-in)."""

from __future__ import annotations

import json
import logging
import os

from services.governance.audit import append_audit, new_event

LOGGER = logging.getLogger(__name__)


class ClaimWriteError(RuntimeError):
    pass


def _audit_claim(pg, *, claim_id, workspace_id, action, actor, before=None, after=None) -> None:
    append_audit(pg, new_event(
        workspace_id=str(workspace_id or "ws_default"),
        aggregate_type="claim",
        aggregate_id=str(claim_id),
        action=str(action),
        result="succeeded",
        actor_id=str(actor or "human"),
        before=before or {},
        after=after or {},
    ))


def enabled() -> bool:
    backend = os.environ.get("SCIPAL_CLAIM_WRITE_BACKEND", "").strip().lower()
    return backend in {"postgres", "postgresql", "pg", "1", "true"} and bool(
        os.environ.get("SCIPAL_PG_DSN", "").strip()
    )


def _pg():
    from services.db.pg_pool import pg_connection
    from services.db.tenant_pilot import set_search_path

    pg = pg_connection(os.environ["SCIPAL_PG_DSN"])
    set_search_path(pg, "claims")
    return pg


def audit_denied(claim_id: str, *, action: str, actor: str, reason: str, code: str) -> None:
    try:
        _audit_denied(claim_id, action=action, actor=actor, reason=reason, code=code)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("claim denied audit failed: %s", exc)


def _audit_denied(claim_id: str, *, action: str, actor: str, reason: str, code: str) -> None:
    with _pg() as pg:
        row = pg.execute(
            "SELECT workspace_id, status FROM claims.claim_cards WHERE claim_id=%s",
            (claim_id,),
        ).fetchone()
        if row is None:
            return
        append_audit(pg, new_event(
            workspace_id=str(row["workspace_id"] or "ws_default"),
            aggregate_type="claim", aggregate_id=claim_id,
            action=action, result="denied", actor_id=str(actor or "human"),
            reason=reason, before={"status": row["status"]},
            metadata={"error_code": code},
        ))


def create_claim(card: dict, event: dict) -> None:
    card = dict(card)
    card.setdefault("scope", "working")
    try:
        with _pg() as pg:
            pg.execute(
                "INSERT INTO claims.claim_cards "
                "(claim_id, workspace_id, title, claim_text, claim_type, status, scope, confidence, "
                "qualifiers_json, corpus_json, warrant, backing, rebuttal, strongest_counter, "
                "writing_brief, decision, created_at, updated_at) "
                "VALUES (%(claim_id)s, %(workspace_id)s, %(title)s, %(claim_text)s, %(claim_type)s, "
                "%(status)s, %(scope)s, %(confidence)s, %(qualifiers_json)s, %(corpus_json)s, %(warrant)s, "
                "%(backing)s, %(rebuttal)s, %(strongest_counter)s, %(writing_brief)s, "
                "%(decision)s, %(created_at)s, %(updated_at)s) "
                "ON CONFLICT (claim_id) DO UPDATE SET "
                "title=EXCLUDED.title, claim_text=EXCLUDED.claim_text, claim_type=EXCLUDED.claim_type, "
                "status=EXCLUDED.status, scope=EXCLUDED.scope, confidence=EXCLUDED.confidence, "
                "qualifiers_json=EXCLUDED.qualifiers_json, corpus_json=EXCLUDED.corpus_json, "
                "warrant=EXCLUDED.warrant, backing=EXCLUDED.backing, rebuttal=EXCLUDED.rebuttal, "
                "strongest_counter=EXCLUDED.strongest_counter, writing_brief=EXCLUDED.writing_brief, "
                "decision=EXCLUDED.decision, updated_at=EXCLUDED.updated_at",
                card,
            )
            pg.execute(
                "INSERT INTO claims.claim_card_events (event_id, claim_id, action, actor, note, created_at) "
                "VALUES (%(event_id)s, %(claim_id)s, %(action)s, %(actor)s, %(note)s, %(created_at)s) "
                "ON CONFLICT (event_id) DO NOTHING",
                event,
            )
            _audit_claim(pg, claim_id=card["claim_id"], workspace_id=card.get("workspace_id"),
                         action=event["action"], actor=event.get("actor"),
                         after={"status": card.get("status"), "scope": card.get("scope")})
    except Exception as exc:  # noqa: BLE001
        LOGGER.error("PG claim create failed; refusing SQLite fallback: %s", exc)
        raise ClaimWriteError("claim write backend unavailable") from exc


def add_evidence(evidence: dict, event: dict) -> None:
    try:
        with _pg() as pg:
            claim = pg.execute(
                "SELECT workspace_id FROM claims.claim_cards WHERE claim_id=%s",
                (evidence["claim_id"],),
            ).fetchone()
            if claim is None:
                raise ClaimWriteError("claim not found in PostgreSQL")
            payload = dict(evidence)
            payload.setdefault("computed_json", None)
            if isinstance(payload.get("computed_json"), (dict, list)):
                payload["computed_json"] = json.dumps(payload["computed_json"], ensure_ascii=False)
            pg.execute(
                "INSERT INTO claims.claim_card_evidence "
                "(evidence_id, claim_id, paper_id, node_type, node_id, relation, strength, quote, "
                "rationale, source_type, corpus_snapshot_id, computed_json, created_at) "
                "VALUES (%(evidence_id)s, %(claim_id)s, %(paper_id)s, %(node_type)s, %(node_id)s, "
                "%(relation)s, %(strength)s, %(quote)s, %(rationale)s, %(source_type)s, "
                "%(corpus_snapshot_id)s, %(computed_json)s, %(created_at)s) "
                "ON CONFLICT (evidence_id) DO UPDATE SET "
                "strength=EXCLUDED.strength, quote=EXCLUDED.quote, rationale=EXCLUDED.rationale, "
                "corpus_snapshot_id=COALESCE(EXCLUDED.corpus_snapshot_id, claim_card_evidence.corpus_snapshot_id), "
                "computed_json=COALESCE(EXCLUDED.computed_json, claim_card_evidence.computed_json)",
                payload,
            )
            pg.execute(
                "INSERT INTO claims.claim_card_events (event_id, claim_id, action, actor, note, created_at) "
                "VALUES (%(event_id)s, %(claim_id)s, %(action)s, %(actor)s, %(note)s, %(created_at)s) "
                "ON CONFLICT (event_id) DO NOTHING",
                event,
            )
            _audit_claim(pg, claim_id=evidence["claim_id"], workspace_id=claim["workspace_id"],
                         action=event["action"], actor=event.get("actor"),
                         after={"relation": evidence.get("relation"), "node_id": evidence.get("node_id")})
    except Exception as exc:  # noqa: BLE001
        LOGGER.error("PG claim evidence failed; refusing SQLite fallback: %s", exc)
        raise ClaimWriteError("claim write backend unavailable") from exc


def reanchor_evidence(
    conn,
    *,
    event_id: str,
    evidence_id: str,
    claim_id: str,
    paper_id: str,
    sentence_id: str,
    actor: str,
    detail: str,
    created_at: str,
) -> None:
    """Rewrite one evidence anchor and append its event on the caller's transaction."""
    conn.execute(
        "UPDATE claims.claim_card_evidence SET paper_id=%s,node_id=%s WHERE evidence_id=%s",
        (paper_id, sentence_id, evidence_id),
    )
    conn.execute(
        "INSERT INTO claims.claim_card_events (event_id,claim_id,action,actor,note,created_at) "
        "VALUES (%s,%s,'anchor_repaired',%s,%s,%s) ON CONFLICT (event_id) DO NOTHING",
        (event_id, claim_id, actor, detail, created_at),
    )


def promote_hypothesis_claim(conn, *, card: dict, evidence: dict, event: dict) -> None:
    """Create/reuse a claim card with evidence and event on the caller's transaction."""
    conn.execute(
        "INSERT INTO claims.claim_cards (claim_id,workspace_id,title,claim_text,claim_type,status,confidence,"
        "qualifiers_json,corpus_json,created_at,updated_at) "
        "VALUES (%s,%s,%s,%s,'empirical','draft',0.0,'{}','[]',%s,%s) "
        "ON CONFLICT (claim_id) DO NOTHING",
        (card["claim_id"], card.get("workspace_id") or "ws_default", card["title"], card["claim_text"], card["created_at"], card["updated_at"]),
    )
    conn.execute(
        "INSERT INTO claims.claim_card_evidence "
        "(evidence_id,claim_id,paper_id,node_type,node_id,relation,strength,quote,rationale,source_type,created_at) "
        "VALUES (%s,%s,%s,'sentence',%s,%s,0.5,%s,%s,'literature',%s) "
        "ON CONFLICT (evidence_id) DO NOTHING",
        (
            evidence["evidence_id"], card["claim_id"], evidence["paper_id"], evidence["sentence_id"],
            evidence["relation"], evidence["quote"], evidence["rationale"], evidence["created_at"],
        ),
    )
    conn.execute(
        "INSERT INTO claims.claim_card_events (event_id,claim_id,action,actor,note,created_at) "
        "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING",
        (event["event_id"], card["claim_id"], event["action"], event["actor"], event["note"], event["created_at"]),
    )


def update_claim(claim_id: str, fields: dict, event: dict) -> None:
    assignments = ", ".join(f"{key} = %s" for key in fields)
    try:
        with _pg() as pg:
            current = pg.execute(
                "SELECT workspace_id, status FROM claims.claim_cards WHERE claim_id=%s",
                (claim_id,),
            ).fetchone()
            if current is None:
                raise ClaimWriteError("claim not found in PostgreSQL")
            row = pg.execute(
                f"UPDATE claims.claim_cards SET {assignments} WHERE claim_id = %s RETURNING claim_id",
                [*fields.values(), claim_id],
            ).fetchone()
            if not row:
                raise ClaimWriteError("claim not found in PostgreSQL")
            pg.execute(
                "INSERT INTO claims.claim_card_events (event_id, claim_id, action, actor, note, created_at) "
                "VALUES (%(event_id)s, %(claim_id)s, %(action)s, %(actor)s, %(note)s, %(created_at)s) "
                "ON CONFLICT (event_id) DO NOTHING",
                event,
            )
            _audit_claim(pg, claim_id=claim_id, workspace_id=current["workspace_id"],
                         action=event["action"], actor=event.get("actor"),
                         before={"status": current["status"]}, after={"status": fields.get("status")})
    except ClaimWriteError:
        raise
    except Exception as exc:  # noqa: BLE001
        LOGGER.error("PG claim update failed; refusing SQLite fallback: %s", exc)
        raise ClaimWriteError("claim write backend unavailable") from exc
