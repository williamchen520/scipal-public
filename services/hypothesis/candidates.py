"""S7-B candidate collection. Candidates never become claims automatically."""
from __future__ import annotations

import uuid
from typing import Any

from services.db.pg_pool import core_connection

CANDIDATE_STATUS = {"accepted", "rejected", "deferred"}


def _id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:16]


def extract_candidates(result: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for evidence in result.get("evidence") or []:
        paper_id = str((evidence.get("paper") or {}).get("paper_id") or "")
        if not paper_id:
            continue
        for highlight in evidence.get("highlight") or []:
            sentence_id = str(highlight.get("sentence_id") or "")
            key = (paper_id, sentence_id)
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "paper_id": paper_id,
                "sentence_id": sentence_id or None,
                "relation_proposed": "neutral",
                "source": "local",
            })
    return rows


def add_query(hypothesis_id: str, query_text: str, *, filters: dict[str, Any] | None = None, actor: str = "local") -> dict[str, Any]:
    if not query_text.strip():
        raise ValueError("query_text is required")
    query_id = _id("hq_")
    with core_connection() as pg:
        if not pg.execute("SELECT 1 FROM hypotheses WHERE hypothesis_id=%s", (hypothesis_id,)).fetchone():
            raise ValueError("hypothesis not found")
        pg.execute(
            "INSERT INTO hypothesis_queries (query_id,hypothesis_id,query_text,filters_json,created_by) "
            "VALUES (%s,%s,%s,%s::jsonb,%s)",
            (query_id, hypothesis_id, query_text.strip(), __import__("json").dumps(filters or {}), actor),
        )
        pg.commit()
    return {"query_id": query_id, "hypothesis_id": hypothesis_id, "query_text": query_text.strip()}


def collect(
    hypothesis_id: str,
    query_text: str,
    *,
    retriever: Any | None = None,
    limit: int = 10,
    actor: str = "local",
) -> dict[str, Any]:
    query = add_query(hypothesis_id, query_text, actor=actor)
    run_id = _id("hrun_")
    with core_connection() as pg:
        pg.execute(
            "INSERT INTO hypothesis_search_runs (run_id,query_id,status) VALUES (%s,%s,'running')",
            (run_id, query["query_id"]),
        )
        pg.commit()
    try:
        if retriever is None:
            from services.search.unified_retriever import UnifiedRetriever

            retriever = UnifiedRetriever(rerank=False, graph_expand=False)
        result = retriever.to_evidence_json(query_text, top_paragraphs=max(1, min(limit, 20)))
        rows = extract_candidates(result)[: max(1, min(limit, 50))]
        with core_connection() as pg:
            for row in rows:
                pg.execute(
                    "INSERT INTO hypothesis_candidates "
                    "(candidate_id,hypothesis_id,query_id,paper_id,sentence_id,relation_proposed,source) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (hypothesis_id,paper_id,sentence_id) DO NOTHING",
                    (_id("hcand_"), hypothesis_id, query["query_id"], row["paper_id"], row["sentence_id"], row["relation_proposed"], row["source"]),
                )
            pg.execute(
                "UPDATE hypothesis_search_runs SET status='completed',result_count=%s,finished_at=now() WHERE run_id=%s",
                (len(rows), run_id),
            )
            pg.commit()
        return {"query_id": query["query_id"], "run_id": run_id, "candidates": len(rows)}
    except Exception as exc:
        with core_connection() as pg:
            pg.execute("UPDATE hypothesis_search_runs SET status='failed',finished_at=now() WHERE run_id=%s", (run_id,))
            pg.commit()
        raise RuntimeError(f"candidate collection failed: {exc}") from exc


def accept_candidate(
    candidate_id: str,
    claim_id: str,
    *,
    relation: str = "",
    actor: str = "local",
    rationale: str = "",
) -> dict[str, Any]:
    with core_connection() as pg:
        candidate = pg.execute(
            "SELECT * FROM hypothesis_candidates WHERE candidate_id=%s FOR UPDATE", (candidate_id,)
        ).fetchone()
        if not candidate:
            raise ValueError("candidate not found")
        if str(candidate["status"]) not in {"proposed", "deferred"}:
            raise ValueError(f"candidate status is {candidate['status']}")
        if not pg.execute("SELECT 1 FROM claim_cards WHERE claim_id=%s", (claim_id,)).fetchone():
            raise ValueError("claim not found; create the claim manually first")
        chosen = relation or str(candidate["relation_proposed"] or "neutral")
        if chosen not in {"supports", "opposes", "neutral"}:
            raise ValueError("invalid relation")
        pg.execute(
            "INSERT INTO hypothesis_claims (hypothesis_id,claim_id,relation,added_by,note) "
            "VALUES (%s,%s,%s,%s,%s) "
            "ON CONFLICT (hypothesis_id,claim_id) DO UPDATE SET relation=EXCLUDED.relation, note=EXCLUDED.note",
            (candidate["hypothesis_id"], claim_id, chosen, actor, rationale),
        )
        pg.execute(
            "UPDATE hypothesis_candidates SET status='accepted',reviewed_by=%s,reviewed_at=now(),rationale=%s "
            "WHERE candidate_id=%s",
            (actor, rationale, candidate_id),
        )
        from services.hypothesis.registry import _event

        _event(pg, str(candidate["hypothesis_id"]), f"candidate_accepted:{chosen}", actor, claim_id)
        pg.commit()
    return {"candidate_id": candidate_id, "claim_id": claim_id, "relation": chosen, "status": "accepted"}


def coverage(hypothesis_id: str) -> dict[str, Any]:
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT status,count(*) AS n FROM hypothesis_candidates WHERE hypothesis_id=%s GROUP BY status",
            (hypothesis_id,),
        ).fetchall()
        by_query = pg.execute(
            "SELECT q.query_id,q.query_text,count(c.candidate_id) AS candidates "
            "FROM hypothesis_queries q LEFT JOIN hypothesis_candidates c ON c.query_id=q.query_id "
            "WHERE q.hypothesis_id=%s GROUP BY q.query_id,q.query_text ORDER BY q.created_at",
            (hypothesis_id,),
        ).fetchall()
    return {
        "by_status": {str(row["status"]): int(row["n"]) for row in rows},
        "by_query": [dict(row) for row in by_query],
        "mechanism_coverage": "not_available_until_hypothesis_mechanisms",
    }


def list_candidates(hypothesis_id: str, status: str = "") -> list[dict[str, Any]]:
    with core_connection() as pg:
        sql = "SELECT * FROM hypothesis_candidates WHERE hypothesis_id=%s"
        args: list[Any] = [hypothesis_id]
        if status:
            sql += " AND status=%s"
            args.append(status)
        sql += " ORDER BY created_at DESC LIMIT 200"
        return [dict(row) for row in pg.execute(sql, args).fetchall()]


def review(candidate_id: str, status: str, *, actor: str = "local", rationale: str = "") -> dict[str, Any]:
    if status not in CANDIDATE_STATUS:
        raise ValueError("status must be accepted/rejected/deferred")
    with core_connection() as pg:
        row = pg.execute(
            "UPDATE hypothesis_candidates SET status=%s,reviewed_by=%s,reviewed_at=now(),rationale=%s "
            "WHERE candidate_id=%s RETURNING *",
            (status, actor, rationale, candidate_id),
        ).fetchone()
        if not row:
            raise ValueError("candidate not found")
        pg.commit()
    return dict(row)
