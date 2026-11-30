"""S2 re-anchor stale claim evidence by exact quote match.

Never invents a span. A quote is repaired only when it resolves to exactly one
sentence, preferring the paper root (paper_PMC...).
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import core_connection, pg_connection
from services.db.tenant_pilot import set_search_path
from services.evidence.anchors import corpus_dsn


def normalize_quote(text: str) -> str:
    value = (text or "").replace("\u00ad", "").replace("\u2010", "-").replace("\u2011", "-")
    return re.sub(r"\s+", " ", value).strip().lower()


def paper_root(paper_id: str) -> str:
    parts = (paper_id or "").split("_")
    return "_".join(parts[:2]) if len(parts) >= 2 else (paper_id or "")


def find_anchor(evidence: dict[str, Any], conn) -> dict[str, Any] | None:
    quote = normalize_quote(str(evidence.get("quote") or ""))
    if len(quote) < 12:
        return None
    root = paper_root(str(evidence.get("paper_id") or ""))
    candidates = conn.execute(
        "SELECT sentence_id,paper_id,text FROM sentences "
        "WHERE paper_id=%s OR paper_id LIKE %s",
        (root, root + "\\_%"),
    ).fetchall()
    matches = [row for row in candidates if normalize_quote(str(row["text"])) == quote]
    if len(matches) == 1:
        return {"sentence_id": matches[0]["sentence_id"], "paper_id": matches[0]["paper_id"], "text": matches[0]["text"]}
    # Fall back to a global exact match only when unambiguous.
    rows = conn.execute("SELECT sentence_id,paper_id,text FROM sentences").fetchall()
    matches = [row for row in rows if normalize_quote(str(row["text"])) == quote]
    return {"sentence_id": matches[0]["sentence_id"], "paper_id": matches[0]["paper_id"], "text": matches[0]["text"]} if len(matches) == 1 else None


def repair(*, apply: bool = False) -> dict[str, Any]:
    with core_connection() as pg:
        evidence = [dict(row) for row in pg.execute(
            "SELECT evidence_id,claim_id,paper_id,node_id,quote FROM claims.claim_card_evidence "
            "WHERE node_type='sentence' ORDER BY claim_id,evidence_id"
        ).fetchall()]
    results: list[dict[str, Any]] = []
    with pg_connection(corpus_dsn()) as corpus:
        for row in evidence:
            anchor = find_anchor(row, corpus)
            if not anchor:
                results.append({"evidence_id": row["evidence_id"], "claim_id": row["claim_id"], "status": "unresolved"})
                continue
            results.append({
                "evidence_id": row["evidence_id"],
                "claim_id": row["claim_id"],
                "status": "repaired",
                "old_paper_id": row["paper_id"],
                "new_paper_id": anchor["paper_id"],
                "new_sentence_id": anchor["sentence_id"],
            })
    if apply:
        now = datetime.now(timezone.utc).isoformat()
        with core_connection() as pg:
            for item in results:
                if item["status"] != "repaired":
                    continue
                pg.execute(
                    "UPDATE claims.claim_card_evidence SET paper_id=%s,node_id=%s WHERE evidence_id=%s",
                    (item["new_paper_id"], item["new_sentence_id"], item["evidence_id"]),
                )
                event_id = "evt_" + hashlib.sha1(
                    f"{item['evidence_id']}:anchor_repaired:{now}".encode()
                ).hexdigest()[:16]
                pg.execute(
                    "INSERT INTO claims.claim_card_events (event_id,claim_id,action,actor,note,created_at) "
                    "VALUES (%s,%s,'anchor_repaired','s2_reanchor',%s,%s) ON CONFLICT (event_id) DO NOTHING",
                    (event_id, item["claim_id"], json.dumps(item, ensure_ascii=False), now),
                )
            pg.commit()
    repaired = sum(1 for item in results if item["status"] == "repaired")
    unresolved = sum(1 for item in results if item["status"] == "unresolved")
    return {"repaired": repaired, "unresolved": unresolved, "results": results, "applied": bool(apply)}


def apply_candidate(
    claim_id: str,
    evidence_id: str,
    sentence_id: str,
    *,
    actor: str = "human",
) -> dict[str, Any]:
    """Apply one human-selected candidate after re-checking the corpus quote."""
    if not corpus_dsn():
        raise ValueError("corpus DSN is not configured")
    with core_connection() as pg:
        set_search_path(pg, "claims")
        row = pg.execute(
            "SELECT evidence_id,claim_id,paper_id,node_id,quote FROM claims.claim_card_evidence "
            "WHERE evidence_id=%s AND claim_id=%s AND node_type='sentence'",
            (evidence_id, claim_id),
        ).fetchone()
    if not row:
        raise ValueError("evidence not found for claim")
    evidence = dict(row) if not isinstance(row, dict) else row
    with pg_connection(corpus_dsn()) as corpus:
        candidate = corpus.execute(
            "SELECT sentence_id,paper_id,text FROM sentences WHERE sentence_id=%s",
            (sentence_id,),
        ).fetchone()
    if not candidate:
        raise ValueError("candidate sentence not found")
    candidate_sentence, candidate_paper, candidate_text = candidate["sentence_id"], candidate["paper_id"], candidate["text"]
    if normalize_quote(str(candidate_text)) != normalize_quote(str(evidence.get("quote") or "")):
        raise ValueError("candidate quote does not match evidence quote")
    now = datetime.now(timezone.utc).isoformat()
    event_id = "evt_" + hashlib.sha1(
        f"{evidence_id}:anchor_repaired:{now}".encode()
    ).hexdigest()[:16]
    detail = {
        "evidence_id": evidence_id,
        "claim_id": claim_id,
        "old_paper_id": evidence.get("paper_id"),
        "old_sentence_id": evidence.get("node_id"),
        "new_paper_id": candidate_paper,
        "new_sentence_id": candidate_sentence,
        "actor": actor,
    }
    with core_connection() as pg:
        set_search_path(pg, "claims")
        pg.execute(
            "UPDATE claims.claim_card_evidence SET paper_id=%s,node_id=%s WHERE evidence_id=%s",
            (candidate_paper, candidate_sentence, evidence_id),
        )
        pg.execute(
            "INSERT INTO claims.claim_card_events (event_id,claim_id,action,actor,note,created_at) "
            "VALUES (%s,%s,'anchor_repaired',%s,%s,%s) ON CONFLICT (event_id) DO NOTHING",
            (event_id, claim_id, actor, json.dumps(detail, ensure_ascii=False), now),
        )
        pg.commit()
    return {"status": "repaired", **detail}


def find_candidates(paper_id: str, quote: str, *, limit: int = 3, dsn: str = "") -> list[dict[str, Any]]:
    """Return read-only candidate sentences for one stale evidence row."""
    normalized = normalize_quote(quote)
    if len(normalized) < 12:
        return []
    dsn = dsn or corpus_dsn()
    if not dsn:
        return []
    root = paper_root(paper_id)
    with pg_connection(dsn) as conn:
        rows = conn.execute(
            "SELECT sentence_id, para_id, paper_id, page, text FROM sentences "
            "WHERE paper_id = %s OR paper_id LIKE %s",
            (root, root + "\\_%"),
        ).fetchall()
    matches = [row for row in rows if normalize_quote(str(row["text"])) == normalized]
    return [
        {
            "sentence_id": row["sentence_id"],
            "para_id": row["para_id"],
            "paper_id": row["paper_id"],
            "page": row["page"],
            "text": row["text"],
        }
        for row in matches[: max(1, limit)]
    ]
