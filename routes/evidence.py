"""Evidence bundle / context drill-down / answer verification routes.

These are the DSH-facing primitives: retrieval returns a structured bundle
(never bare sentences), the agent can drill into a sentence's parent context,
and its answer must pass a deterministic verifier before it becomes formal.
"""

from __future__ import annotations

import os
from typing import Any, Callable

from flask import Blueprint, jsonify, request

from services.qa.evidence_sets import get_evidence_set, register_evidence_set
from services.qa.verify import verify_answer
from services.search.context_expander import ContextExpander
from services.tenancy.web import resolve_workspace


def _fts_bundle(query: str, top_k: int, workspace_id: str = "ws_default") -> dict:
    """Last-resort evidence bundle: PostgreSQL sentence FTS only."""
    from services.db.pg_pool import corpus_connection

    pg = corpus_connection()
    try:
        rows = pg.execute(
            "SELECT sentence_id, paper_id, para_id, text, "
            "ts_rank(search_vector, plainto_tsquery('english', %s)) AS rank "
            "FROM sentences "
            "WHERE workspace_id = %s "
            "AND search_vector @@ plainto_tsquery('english', %s) "
            "ORDER BY rank DESC, sentence_id LIMIT %s",
            (workspace_id, query, query, max(top_k * 3, top_k)),
        ).fetchall()
        if not rows:
            raise RuntimeError("no FTS evidence")
        seen = set()
        evidence = []
        for row in rows:
            para_id = row["para_id"]
            if not para_id or para_id in seen:
                continue
            seen.add(para_id)
            siblings = pg.execute(
                "SELECT sentence_id, text FROM sentences "
                "WHERE para_id = %s AND workspace_id = %s ORDER BY seq LIMIT 3",
                (para_id, workspace_id),
            ).fetchall()
            evidence.append(
                {
                    "paper_id": row["paper_id"],
                    "para_id": para_id,
                    "section_path": [],
                    "text": row["text"] or "",
                    "highlight": [{"sentence_id": row["sentence_id"], "text": row["text"]}],
                    "matched_sentences": [
                        {"sentence_id": item["sentence_id"], "text": item["text"]}
                        for item in siblings
                    ],
                    "paragraph_details": [
                        {
                            "para_id": para_id,
                            "sentence_ids": [item["sentence_id"] for item in siblings],
                            "text": " ".join((item["text"] or "") for item in siblings),
                        }
                    ],
                }
            )
            if len(evidence) >= top_k:
                break
    finally:
        pg.close()
    return {
        "query": query,
        "evidence": evidence,
        "sufficient": bool(evidence),
        "sufficiency": {"sufficient": bool(evidence), "reason": "fts_fallback"},
        "summaries": [],
    }


def build_evidence_blueprint(
    *,
    db_path,
    get_retriever: Callable[[], Any],
    log: Any,
    sentence_lookup: Callable[[str, str], Any] | None = None,
    get_fallback_retriever: Callable[[], Any] | None = None,
    context_expander: Any | None = None,
) -> Blueprint:
    bp = Blueprint("evidence", __name__, url_prefix="/api")
    expander = context_expander or ContextExpander(db_path)

    def _sentence(paper_id: str, sentence_id: str, workspace_id: str):
        if sentence_lookup is not None:
            return sentence_lookup(paper_id, sentence_id)
        from services.db.pg_pool import corpus_connection

        pg = corpus_connection()
        try:
            return pg.execute(
                "SELECT sentence_id, para_id, paper_id, text, page, bbox, section_id "
                "FROM sentences WHERE paper_id = %s AND sentence_id = %s AND workspace_id = %s",
                (paper_id, sentence_id, workspace_id),
            ).fetchone()
        finally:
            pg.close()

    @bp.route("/evidence/search", methods=["GET", "POST"])
    def evidence_search():
        if request.method == "POST":
            data = request.get_json(silent=True) or {}
        else:
            data = request.args
        workspace_id = resolve_workspace(db_path=db_path)
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 401
        query = (data.get("query") or data.get("q") or "").strip()
        if not query:
            return jsonify({"error": "缺少 query"}), 400
        paper_id = (data.get("paper_id") or "").strip() or None
        top_k = int(data.get("top_k") or data.get("top_paragraphs") or 10)
        top_k = min(max(top_k, 1), 50)
        try:
            retriever = get_retriever()
            bundle = retriever.to_evidence_json(
                query, paper_id=paper_id, top_paragraphs=top_k
            )
        except Exception as exc:  # noqa: BLE001
            fallback = get_fallback_retriever() if get_fallback_retriever else None
            if fallback is None:
                log.exception("evidence search failed")
                return jsonify({"error": "evidence search unavailable"}), 500
            log.warning("evidence backend failed; falling back to unified: %s", exc)
            try:
                bundle = fallback.to_evidence_json(
                    query, paper_id=paper_id, top_paragraphs=top_k
                )
            except Exception as fallback_exc:  # noqa: BLE001
                log.warning("unified fallback failed; trying FTS: %s", fallback_exc)
                try:
                    bundle = _fts_bundle(query, top_k, workspace_id)
                except Exception as fts_exc:  # noqa: BLE001
                    log.exception("evidence FTS fallback failed")
                    return jsonify({"error": "evidence search unavailable"}), 503
        raw_audit = data.get("audit")
        requested = "" if raw_audit is None else str(raw_audit).strip().lower()
        audit_mode = os.environ.get("SCIPAL_EVIDENCE_AUDIT", "").strip().lower()
        enabled = requested in {"1", "true", "yes", "on"} or (
            requested not in {"0", "false", "no", "off"} and audit_mode in {"1", "true", "yes", "on", "required"}
        )
        if enabled:
            from services.audit.retrieval_audit import build_audit_record, validate_audit_record

            audit = build_audit_record(
                query=query,
                bundle=bundle,
                config_id=os.environ.get("SCIPAL_RETRIEVAL_CONFIG_ID", ""),
            )
            errors = validate_audit_record(audit)
            from services.audit.queue import enqueue

            enqueue(audit=audit, source="evidence")
            bundle["audit"] = audit
            if errors and audit_mode == "required":
                return jsonify({"error": "audit validation failed", "audit": audit}), 503
        try:
            evidence_set_id = register_evidence_set(bundle.get("evidence") or [])
        except Exception:  # noqa: BLE001 - retrieval still usable without verify token
            log.exception("evidence set registration failed")
            evidence_set_id = None
        if evidence_set_id:
            bundle["evidence_set_id"] = evidence_set_id
        return jsonify(bundle)

    @bp.route("/evidence/context", methods=["GET"])
    def evidence_context():
        workspace_id = resolve_workspace(db_path=db_path)
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 401
        paper_id = request.args.get("paper_id", "").strip()
        sentence_id = request.args.get("sentence_id", "").strip()
        para_id = request.args.get("para_id", "").strip()
        before = int(request.args.get("before", 1))
        after = int(request.args.get("after", 1))
        query = request.args.get("query", "").strip()

        sentence = None
        if sentence_id:
            if not paper_id:
                return jsonify({"error": "sentence_id 需要同时提供 paper_id"}), 400
            sentence = _sentence(paper_id, sentence_id, workspace_id)
            if not sentence:
                return jsonify({"error": "sentence not found"}), 404
            para_id = sentence["para_id"]
            query = query or sentence["text"][:300]
        if not para_id:
            return jsonify({"error": "需要 para_id 或 sentence_id"}), 400

        units = expander.expand(
            [{"para_id": para_id, "score": 1.0}],
            mode="window",
            max_parents=1,
            window_before=before,
            window_after=after,
            query=query or None,
        )
        if not units:
            return jsonify({"error": "paragraph not found"}), 404
        unit = units[0]
        return jsonify(
            {
                "paper_id": unit["paper_id"],
                "section_path": unit.get("section_path") or [],
                "page": unit.get("page"),
                "sentence": dict(sentence) if sentence else None,
                "text": unit["text"],
                "paragraphs": [p.get("text", "") for p in unit.get("paragraphs") or []],
                "matched_sentences": unit.get("matched_sentences") or [],
            }
        )

    @bp.route("/verify", methods=["POST"])
    def verify():
        data = request.get_json(silent=True) or {}
        answer = data.get("answer", "")
        if not answer.strip():
            return jsonify({"error": "缺少 answer"}), 400
        evidence_set_id = str(data.get("evidence_set_id") or "").strip()
        if not evidence_set_id:
            return jsonify(
                {
                    "error": (
                        "缺少 evidence_set_id；请先调用 /api/evidence/search "
                        "并使用返回的 evidence_set_id"
                    )
                }
            ), 400
        evidence = get_evidence_set(evidence_set_id)
        if not evidence:
            return jsonify({"error": "evidence set not found or expired"}), 404
        # Caller-provided evidence/evidence_ids are deliberately ignored: only
        # the server-issued snapshot can define the allowed citation set.
        report = verify_answer(
            answer,
            evidence_ids=[item["evidence_id"] for item in evidence],
            evidence=evidence,
        )
        report["evidence_set_id"] = evidence_set_id
        return jsonify(report)

    return bp
