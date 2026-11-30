"""S7-B candidate collection. Candidates never become claims automatically."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection

CANDIDATE_STATUS = {"accepted", "rejected", "deferred"}
REVIEW_STATUS = {"accepted", "rejected", "deferred"}
ALLOWED_REVIEW = {
    "proposed": {"accepted", "rejected", "deferred"},
    "deferred": {"accepted", "rejected"},
    "accepted": set(),
    "rejected": set(),
}

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "after",
    "before", "their", "there", "these", "those", "using", "based", "study",
    "results", "conclusion", "background", "methods", "objective", "aim",
}


def _id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:16]


def _terms(text: str) -> set[str]:
    normalized = (
        (text or "")
        .lower()
        .replace("\u2010", "-")
        .replace("\u2011", "-")
        .replace("\u2012", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    return {
        token for token in re.findall(r"[a-z0-9][a-z0-9-]{2,}", normalized)
        if token not in STOPWORDS
    }


SUPPORT_MARKERS = (
    "supports", "support", "confirms", "confirm", "consistent with",
    "evidence for", "demonstrates", "associated with",
)
OPPOSE_MARKERS = (
    "contradicts", "contradict", "challenges", "challenge", "refutes", "refute",
    "does not support", "no evidence", "failed to", "fail to", "argues against",
)


def classify_relation(statement: str, text: str) -> str:
    """Conservative relation proposal; human review remains mandatory."""
    lowered = (text or "").lower()
    statement_terms = _terms(statement)
    text_terms = _terms(text)
    overlap = statement_terms & text_terms
    if len(overlap) < 2:
        return "neutral"
    support = any(marker in lowered for marker in SUPPORT_MARKERS)
    oppose = any(marker in lowered for marker in OPPOSE_MARKERS)
    if support and not oppose:
        return "supports"
    if oppose and not support:
        return "opposes"
    return "neutral"


def is_relevant(text: str, query: str, min_overlap: int = 2) -> bool:
    if not query.strip():
        return True
    query_terms = _terms(query)
    if not query_terms:
        return True
    return len(query_terms & _terms(text)) >= min_overlap


def extract_candidates(
    result: dict[str, Any],
    *,
    query: str = "",
    statement: str = "",
    min_overlap: int = 2,
    max_per_paper: int = 2,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    per_paper: dict[str, int] = {}
    for evidence in result.get("evidence") or []:
        paper_id = str((evidence.get("paper") or {}).get("paper_id") or "")
        if not paper_id:
            continue
        for highlight in evidence.get("highlight") or []:
            sentence_id = str(highlight.get("sentence_id") or "")
            text = str(highlight.get("text") or "")
            key = (paper_id, sentence_id)
            if key in seen:
                continue
            if per_paper.get(paper_id, 0) >= max_per_paper:
                continue
            if query and not is_relevant(f"{text} {evidence.get('text','')}", query, min_overlap):
                continue
            seen.add(key)
            per_paper[paper_id] = per_paper.get(paper_id, 0) + 1
            rows.append({
                "paper_id": paper_id,
                "sentence_id": sentence_id or None,
                "relation_proposed": classify_relation(statement, text),
                "source": "local",
            })
    return rows


def add_mechanism(hypothesis_id: str, label: str, description: str = "") -> dict[str, Any]:
    if not label.strip():
        raise ValueError("mechanism label is required")
    mechanism_id = _id("hmech_")
    with core_connection() as pg:
        if not pg.execute("SELECT 1 FROM hypotheses WHERE hypothesis_id=%s", (hypothesis_id,)).fetchone():
            raise ValueError("hypothesis not found")
        pg.execute(
            "INSERT INTO hypothesis_mechanisms (mechanism_id,hypothesis_id,label,description) "
            "VALUES (%s,%s,%s,%s)",
            (mechanism_id, hypothesis_id, label.strip(), description),
        )
        pg.commit()
    return {"mechanism_id": mechanism_id, "hypothesis_id": hypothesis_id, "label": label.strip()}


def list_mechanisms(hypothesis_id: str) -> list[dict[str, Any]]:
    with core_connection() as pg:
        return [dict(row) for row in pg.execute(
            "SELECT * FROM hypothesis_mechanisms WHERE hypothesis_id=%s ORDER BY created_at",
            (hypothesis_id,),
        ).fetchall()]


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
    mechanism_id: str = "",
) -> dict[str, Any]:
    if mechanism_id:
        with core_connection() as pg:
            mech = pg.execute(
                "SELECT 1 FROM hypothesis_mechanisms WHERE mechanism_id=%s AND hypothesis_id=%s",
                (mechanism_id, hypothesis_id),
            ).fetchone()
        if not mech:
            raise ValueError("mechanism not found for this hypothesis")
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
        with core_connection() as pg:
            statement_row = pg.execute(
                "SELECT v.statement,v.version AS based_on_version FROM hypotheses h JOIN hypothesis_versions v "
                "ON v.hypothesis_id=h.hypothesis_id AND v.version=h.current_version "
                "WHERE h.hypothesis_id=%s",
                (hypothesis_id,),
            ).fetchone()
        statement = str(statement_row["statement"]) if statement_row else ""
        based_on_version = int(statement_row["based_on_version"]) if statement_row else None
        rows = extract_candidates(
            result, query=query_text, statement=statement, min_overlap=2, max_per_paper=2
        )[: max(1, min(limit, 50))]
        with core_connection() as pg:
            for row in rows:
                pg.execute(
                    "INSERT INTO hypothesis_candidates "
                    "(candidate_id,hypothesis_id,query_id,paper_id,sentence_id,relation_proposed,source,mechanism_id,based_on_version) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (hypothesis_id,paper_id,sentence_id) DO UPDATE SET "
                    "mechanism_id=COALESCE(EXCLUDED.mechanism_id,hypothesis_candidates.mechanism_id), "
                    "relation_proposed=CASE WHEN hypothesis_candidates.status='proposed' "
                    "THEN EXCLUDED.relation_proposed ELSE hypothesis_candidates.relation_proposed END, "
                    "based_on_version=CASE WHEN hypothesis_candidates.status='proposed' "
                    "THEN EXCLUDED.based_on_version ELSE hypothesis_candidates.based_on_version END",
                    (_id("hcand_"), hypothesis_id, query["query_id"], row["paper_id"], row["sentence_id"], row["relation_proposed"], row["source"], mechanism_id or None, based_on_version),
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
        if not pg.execute("SELECT 1 FROM claims.claim_cards WHERE claim_id=%s", (claim_id,)).fetchone():
            raise ValueError("claim not found; create the claim manually first")
        chosen = relation or str(candidate["relation_proposed"] or "neutral")
        if chosen not in {"supports", "opposes", "neutral"}:
            raise ValueError("invalid relation")
        pg.execute(
            "INSERT INTO hypothesis_claims (hypothesis_id,claim_id,relation,added_by,note,based_on_version) "
            "VALUES (%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (hypothesis_id,claim_id) DO UPDATE SET relation=EXCLUDED.relation, "
            "note=EXCLUDED.note, based_on_version=EXCLUDED.based_on_version",
            (candidate["hypothesis_id"], claim_id, chosen, actor, rationale, candidate.get("based_on_version")),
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


def promote_candidate(
    candidate_id: str,
    claim_text: str,
    *,
    title: str = "",
    relation: str = "neutral",
    actor: str = "local",
    rationale: str = "",
) -> dict[str, Any]:
    """Human-confirmed promotion: create a claim and its evidence from a candidate."""
    if relation not in {"supports", "opposes", "neutral"}:
        raise ValueError("invalid relation")
    if not claim_text.strip():
        raise ValueError("claim_text is required")
    with core_connection() as pg:
        candidate = pg.execute(
            "SELECT * FROM hypothesis_candidates WHERE candidate_id=%s FOR UPDATE", (candidate_id,)
        ).fetchone()
        if not candidate:
            raise ValueError("candidate not found")
        if str(candidate["status"]) not in {"proposed", "deferred"}:
            raise ValueError(f"candidate status is {candidate['status']}")
        sentence_id = str(candidate["sentence_id"] or "")
        if not sentence_id:
            raise ValueError("candidate has no sentence_id")
        from services.evidence.anchors import corpus_dsn
        from services.db.pg_pool import pg_connection

        with pg_connection(corpus_dsn()) as corpus:
            sentence = corpus.execute(
                "SELECT paper_id,text FROM sentences WHERE sentence_id=%s", (sentence_id,)
            ).fetchone()
        if not sentence:
            raise ValueError("candidate sentence not found in corpus")
        paper_id, quote = str(sentence["paper_id"]), str(sentence["text"])
        now = datetime.now(timezone.utc).isoformat()
        claim_id = "claim_" + hashlib.sha1(f"{claim_text}:{sentence_id}".encode()).hexdigest()[:12]
        evidence_id = "cev_" + hashlib.sha1(f"{claim_id}:{sentence_id}:{relation}".encode()).hexdigest()[:14]
        event_id = "evt_" + hashlib.sha1(f"{claim_id}:promote:{candidate_id}".encode()).hexdigest()[:12]
        pg.execute(
            "INSERT INTO claims.claim_cards (claim_id,workspace_id,title,claim_text,claim_type,status,confidence,"
            "qualifiers_json,corpus_json,created_at,updated_at) "
            "VALUES (%s,'ws_default',%s,%s,'empirical','draft',0.0,'{}','[]',%s,%s) "
            "ON CONFLICT (claim_id) DO NOTHING",
            (claim_id, title.strip() or claim_text.strip()[:80], claim_text.strip(), now, now),
        )
        pg.execute(
            "INSERT INTO claims.claim_card_evidence "
            "(evidence_id,claim_id,paper_id,node_type,node_id,relation,strength,quote,rationale,source_type,created_at) "
            "VALUES (%s,%s,%s,'sentence',%s,%s,0.5,%s,%s,'literature',%s) "
            "ON CONFLICT (evidence_id) DO NOTHING",
            (evidence_id, claim_id, paper_id, sentence_id, relation, quote, rationale, now),
        )
        pg.execute(
            "INSERT INTO claims.claim_card_events (event_id,claim_id,action,actor,note,created_at) "
            "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING",
            (event_id, claim_id, f"candidate_promoted:{relation}", actor, candidate_id, now),
        )
        pg.execute(
            "INSERT INTO hypothesis_claims (hypothesis_id,claim_id,relation,added_by,note,based_on_version) "
            "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (hypothesis_id,claim_id) "
            "DO UPDATE SET relation=EXCLUDED.relation, note=EXCLUDED.note, "
            "based_on_version=EXCLUDED.based_on_version",
            (candidate["hypothesis_id"], claim_id, relation, actor, rationale, candidate.get("based_on_version")),
        )
        pg.execute(
            "UPDATE hypothesis_candidates SET status='accepted',reviewed_by=%s,reviewed_at=now(),rationale=%s "
            "WHERE candidate_id=%s",
            (actor, rationale, candidate_id),
        )
        from services.hypothesis.registry import _event

        _event(pg, str(candidate["hypothesis_id"]), f"candidate_promoted:{relation}", actor, claim_id)
        pg.commit()
    return {
        "candidate_id": candidate_id,
        "claim_id": claim_id,
        "evidence_id": evidence_id,
        "hypothesis_id": str(candidate["hypothesis_id"]),
        "relation": relation,
    }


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
        by_mechanism = pg.execute(
            "SELECT m.mechanism_id,m.label,count(c.candidate_id) AS candidates, "
            "count(c.candidate_id) FILTER (WHERE c.status='accepted') AS accepted "
            "FROM hypothesis_mechanisms m LEFT JOIN hypothesis_candidates c ON c.mechanism_id=m.mechanism_id "
            "WHERE m.hypothesis_id=%s GROUP BY m.mechanism_id,m.label ORDER BY m.created_at",
            (hypothesis_id,),
        ).fetchall()
    return {
        "by_status": {str(row["status"]): int(row["n"]) for row in rows},
        "by_query": [dict(row) for row in by_query],
        "by_mechanism": [dict(row) for row in by_mechanism],
    }


def list_candidates(hypothesis_id: str, status: str = "") -> list[dict[str, Any]]:
    with core_connection() as pg:
        version_row = pg.execute(
            "SELECT current_version FROM hypotheses WHERE hypothesis_id=%s",
            (hypothesis_id,),
        ).fetchone()
        current_version = int(version_row["current_version"]) if version_row else None
        sql = "SELECT * FROM hypothesis_candidates WHERE hypothesis_id=%s"
        args: list[Any] = [hypothesis_id]
        if status:
            sql += " AND status=%s"
            args.append(status)
        sql += " ORDER BY created_at DESC LIMIT 200"
        rows = [dict(row) for row in pg.execute(sql, args).fetchall()]
    for row in rows:
        based_on = row.get("based_on_version")
        row["stale"] = (
            current_version is not None
            and based_on is not None
            and int(based_on) < current_version
        )
    return rows


def review(candidate_id: str, status: str, *, actor: str = "local", rationale: str = "") -> dict[str, Any]:
    if status not in REVIEW_STATUS:
        raise ValueError("status must be accepted/rejected/deferred")
    with core_connection() as pg:
        current = pg.execute(
            "SELECT status FROM hypothesis_candidates WHERE candidate_id=%s FOR UPDATE",
            (candidate_id,),
        ).fetchone()
        if not current:
            raise ValueError("candidate not found")
        previous = str(current["status"])
        if status not in ALLOWED_REVIEW.get(previous, set()):
            raise ValueError(f"invalid transition: {previous} -> {status}")
        row = pg.execute(
            "UPDATE hypothesis_candidates SET status=%s,reviewed_by=%s,reviewed_at=now(),rationale=%s "
            "WHERE candidate_id=%s RETURNING *",
            (status, actor, rationale, candidate_id),
        ).fetchone()
        pg.commit()
    return dict(row)


def reopen(candidate_id: str, *, actor: str = "local") -> dict[str, Any]:
    """Explicitly return a deferred candidate to proposed."""
    with core_connection() as pg:
        current = pg.execute(
            "SELECT status FROM hypothesis_candidates WHERE candidate_id=%s FOR UPDATE",
            (candidate_id,),
        ).fetchone()
        if not current:
            raise ValueError("candidate not found")
        if str(current["status"]) != "deferred":
            raise ValueError("only deferred candidates can be reopened")
        row = pg.execute(
            "UPDATE hypothesis_candidates SET status='proposed',reviewed_by=%s,reviewed_at=now() "
            "WHERE candidate_id=%s RETURNING *",
            (actor, candidate_id),
        ).fetchone()
        pg.commit()
    return dict(row)
