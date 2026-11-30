"""Claim pilot HTTP API: cards, evidence search, decisions."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

import os

from services.claims import service as default_service
from services.security.human_action import require_human_action
from services.security.principal import current


def _pg_read() -> bool:
    return os.environ.get("SCIPAL_CLAIMS_BACKEND", "").strip().lower() in {
        "postgres", "postgresql", "pg", "1", "true"
    }


def build_claims_blueprint(*, db_path, log=None, get_llm=None, get_retriever=None, service=None) -> Blueprint:
    bp = Blueprint("claims", __name__, url_prefix="/api/claims")

    @bp.before_request
    def _claim_owner():
        claim_id = (request.view_args or {}).get("claim_id")
        if not claim_id:
            return None
        principal = current()
        if principal is None:
            return None
        try:
            claim = service.get_claim(None, str(claim_id))
        except Exception:  # noqa: BLE001
            return None
        if not claim:
            return jsonify({"error": "claim not found"}), 404
        workspace = str(claim.get("workspace_id") or "")
        if workspace and principal.workspace_id and workspace != principal.workspace_id:
            return jsonify({"error": "claim not found"}), 404
        owner = str(claim.get("owner_id") or "")
        if owner and principal.kind == "user" and owner != principal.user_id:
            return jsonify({"error": "claim not found"}), 404
        return None
    service = service or default_service
    service.ensure_schema(db_path)

    @bp.get("")
    @bp.get("/")
    def listing():
        if _pg_read():
            from services.claims import pg_read

            rows = pg_read.list_claims()
        else:
            conn = service.connect(db_path)
            try:
                rows = service.list_claims(conn)
            finally:
                conn.close()
        principal = current()
        if principal is not None:
            rows = [row for row in rows if str(row.get("workspace_id") or "") in {"", principal.workspace_id}]
        return jsonify({"claims": rows})

    def _with_anchors(claim: dict) -> dict:
        if request.args.get("include_anchors") != "1":
            return claim
        from services.evidence.anchors import attach_anchors

        claim["evidence"] = attach_anchors(list(claim.get("evidence") or []))
        return claim

    @bp.get("/<claim_id>")
    def detail(claim_id: str):
        if _pg_read():
            from services.projections.claims import claim_detail

            claim = claim_detail(
                claim_id,
                include_anchors=request.args.get("include_anchors") == "1",
            )
            if not claim:
                return jsonify({"error": "claim not found"}), 404
            return jsonify(claim)
        conn = service.connect(db_path)
        try:
            claim = service.get_claim(conn, claim_id)
            if not claim:
                return jsonify({"error": "claim not found"}), 404
            return jsonify(_with_anchors(claim))
        finally:
            conn.close()


    @bp.get("/<claim_id>/evidence-audit")
    def evidence_audit(claim_id: str):
        claim = None
        if _pg_read():
            from services.projections.claims import claim_detail

            claim = claim_detail(claim_id)
        else:
            conn = service.connect(db_path)
            try:
                claim = service.get_claim(conn, claim_id)
            finally:
                conn.close()
        if not claim:
            return jsonify({"error": "claim not found"}), 404
        from services.projections.claim_evidence import evidence_audit

        return jsonify(evidence_audit(claim_id, claim))

    @bp.post("/<claim_id>/evidence/<evidence_id>/reanchor")
    def reanchor_evidence(claim_id: str, evidence_id: str):
        from services.security.human_action import require_human_action

        require_human_action()
        data = request.get_json(silent=True) or {}
        sentence_id = str(data.get("sentence_id") or "").strip()
        if not sentence_id:
            return jsonify({"error": "sentence_id required"}), 400
        if not _pg_read():
            return jsonify({"error": "re-anchor requires PostgreSQL claims backend"}), 400
        from services.evidence.reanchor import apply_candidate

        try:
            return jsonify(apply_candidate(claim_id, evidence_id, sentence_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.post("/<claim_id>/search")
    def search(claim_id: str):
        data = request.get_json(silent=True) or {}
        direction = str(data.get("direction") or "support")
        if direction not in {"support", "oppose"}:
            return jsonify({"error": "direction must be support or oppose"}), 400
        if _pg_read():
            from services.claims import pg_search

            try:
                return jsonify(
                    {
                        "candidates": pg_search.search_candidates(
                            claim_id, direction=direction
                        )
                    }
                )
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 404
        conn = service.connect(db_path)
        try:
            return jsonify(
                {"candidates": service.search_candidates(conn, claim_id, direction=direction)}
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        finally:
            conn.close()

    @bp.post("/<claim_id>/interrogate")
    def interrogate(claim_id: str):
        data = request.get_json(silent=True) or {}
        direction = str(data.get("direction") or "support")
        if direction not in {"support", "oppose"}:
            return jsonify({"error": "direction must be support or oppose"}), 400
        use_llm = bool(data.get("use_llm"))
        client = get_llm() if (use_llm and get_llm) else None
        retriever = get_retriever() if get_retriever else None
        if _pg_read():
            from services.claims import pg_search

            try:
                candidates = pg_search.interrogate(
                    claim_id,
                    direction=direction,
                    use_llm=use_llm,
                    llm_client=client,
                    retriever=retriever,
                    limit=min(int(data.get("limit") or 5), 8),
                )
                return jsonify({"candidates": candidates, "use_llm": use_llm})
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 404
        conn = service.connect(db_path)
        try:
            candidates = service.interrogate(
                conn,
                claim_id,
                direction=direction,
                use_llm=use_llm,
                llm_client=client,
                retriever=retriever,
                limit=min(int(data.get("limit") or 5), 8),
            )
            return jsonify({"candidates": candidates, "use_llm": use_llm})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        finally:
            conn.close()

    @bp.post("/<claim_id>/evidence")
    def evidence(claim_id: str):
        data = request.get_json(silent=True) or {}
        sentence_id = str(data.get("sentence_id") or "").strip()
        relation = str(data.get("relation") or "supports").strip()
        if not sentence_id:
            return jsonify({"error": "sentence_id required"}), 400
        if _pg_read():
            from services.claims import pg_write

            try:
                return (
                    jsonify(
                        pg_write.add_evidence(
                            claim_id,
                            sentence_id,
                            relation,
                            rationale=str(data.get("rationale") or ""),
                            strength=float(data.get("strength") or 0.5),
                            corpus_snapshot_id=str(data.get("corpus_snapshot_id") or ""),
                        )
                    ),
                    201,
                )
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
        conn = service.connect(db_path)
        try:
            result = service.add_evidence(
                conn,
                claim_id,
                sentence_id,
                relation,
                rationale=str(data.get("rationale") or ""),
                strength=float(data.get("strength") or 0.5),
                corpus_snapshot_id=str(data.get("corpus_snapshot_id") or ""),
            )
            return jsonify(result), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        finally:
            conn.close()

    @bp.post("/<claim_id>/decision")
    def decision(claim_id: str):
        data = request.get_json(silent=True) or {}
        decision = str(data.get("decision") or "")
        if decision not in {"accept", "revise", "reject", "contest"}:
            return jsonify({"error": "invalid decision"}), 400
        require_human_action()
        principal = current()
        actor = principal.user_id if principal is not None else "human"
        if _pg_read():
            from services.claims import pg_write

            try:
                return jsonify(
                    pg_write.decide(
                        claim_id,
                        decision,
                        note=str(data.get("note") or ""),
                        actor=actor,
                    )
                )
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
        try:
            claim = service.decide(
                conn := service.connect(db_path),
                claim_id,
                decision,
                note=str(data.get("note") or ""),
                actor=actor,
            )
            return jsonify(claim)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        finally:
            try:
                conn.close()
            except Exception:
                pass

    @bp.post("/<claim_id>/scope")
    def set_scope(claim_id: str):
        from services.security.human_action import require_human_action

        require_human_action()
        if not _pg_read():
            return jsonify({"error": "scope requires PostgreSQL claim backend"}), 409
        data = request.get_json(silent=True) or {}
        from services.claims import service as claims_service

        principal = current()
        actor = principal.user_id if principal is not None else "human"
        try:
            return jsonify(
                claims_service.set_scope(
                    claim_id,
                    str(data.get("scope") or ""),
                    actor=actor,
                    note=str(data.get("note") or ""),
                )
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @bp.get("/<claim_id>/formal-gate")
    def formal_gate(claim_id: str):
        if not _pg_read():
            return jsonify({"error": "formal gate requires PostgreSQL claim backend"}), 409
        from services.claims.service import formal_gate as check

        try:
            return jsonify(check(claim_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404

    @bp.post("/<claim_id>/note")
    def note(claim_id: str):
        data = request.get_json(silent=True) or {}
        text = str(data.get("note") or "").strip()
        if not text:
            return jsonify({"error": "note required"}), 400
        if _pg_read():
            from services.claims import pg_write

            try:
                return jsonify(pg_write.add_note(claim_id, text))
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 404
        conn = service.connect(db_path)
        try:
            return jsonify(service.add_note(conn, claim_id, text))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404
        finally:
            conn.close()

    @bp.get("/<claim_id>/disposition")
    def disposition(claim_id: str):
        from services.claims.disposition import get_disposition

        try:
            return jsonify(get_disposition(claim_id))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 404

    @bp.post("/<claim_id>/disposition")
    def set_disposition_route(claim_id: str):
        require_human_action()
        from services.claims.disposition import set_disposition

        data = request.get_json(silent=True) or {}
        principal = current()
        actor = principal.user_id if principal is not None else "human"
        try:
            result = set_disposition(
                claim_id,
                str(data.get("choice") or ""),
                str(data.get("note") or ""),
                actor=actor,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"ok": True, "disposition": result}), 201

    @bp.get("/<claim_id>/events")
    def events(claim_id: str):
        if _pg_read():
            from services.claims import pg_read

            claim = pg_read.get_claim(claim_id)
            if not claim:
                return jsonify({"error": "claim not found"}), 404
            return jsonify({"events": claim.get("events", [])})
        conn = service.connect(db_path)
        try:
            claim = service.get_claim(conn, claim_id)
            if not claim:
                return jsonify({"error": "claim not found"}), 404
            return jsonify({"events": claim.get("events", [])})
        finally:
            conn.close()

    return bp
