"""Build a parsed JATS/HTML paper into the canonical corpus."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any

from services.db.pg_pool import pg_connection

from services.papers.sentences import build_for_paper
from services.observability.tracing import span


class BuildError(RuntimeError):
    """The parsed paper cannot be built."""


def _dsn() -> str:
    value = (
        os.environ.get("SCIPAL_PG_OWNER_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_CORPUS_DSN", "").strip()
    )
    if not value:
        raise BuildError("tenant corpus writer DSN is not configured")
    return value


def paper_id_for(item: dict[str, Any]) -> str:
    override = str(item.get("paper_id_override") or "").strip()
    if override:
        return override
    key = f"{item.get('source_kind')}|{item.get('source_uri')}|{item.get('content_hash')}"
    return "paper_import_" + hashlib.sha1(key.encode()).hexdigest()[:12]


def find_existing_paper_id(
    conn: Any,
    doi: str,
    fallback_id: str,
    *,
    content_hash: str = "",
    source_kind: str = "",
    source_uri: str = "",
) -> str:
    """Reuse by DOI, then content hash, then source URI; never duplicate."""
    value = (doi or "").strip()
    if value:
        row = conn.execute(
            "SELECT paper_id FROM papers WHERE lower(doi)=lower(%s) "
            "AND coalesce(doi,'') <> '' AND paper_id <> %s LIMIT 1",
            (value, fallback_id),
        ).fetchone()
        if row:
            return str(row[0])
    if content_hash:
        row = conn.execute(
            "SELECT paper_id FROM paper_sources WHERE metadata->>'content_hash'=%s LIMIT 1",
            (content_hash,),
        ).fetchone()
        if row:
            return str(row[0])
    if source_uri:
        row = conn.execute(
            "SELECT paper_id FROM paper_sources WHERE source_kind=%s AND source_uri=%s LIMIT 1",
            (source_kind, source_uri),
        ).fetchone()
        if row:
            return str(row[0])
    return fallback_id


def _paragraph_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for section in payload.get("sections") or []:
        title = str(section.get("title") or "")
        for text in section.get("paragraphs") or []:
            text = str(text).strip()
            if text:
                rows.append(
                    {
                        "section_path": title,
                        "section_level1": "body",
                        "section_level2": title,
                        "text": text,
                    }
                )
    if not rows:
        raise BuildError("parsed paper has no paragraphs")
    return rows


def build_paper(
    paper_id: str,
    payload: dict[str, Any],
    *,
    source_kind: str,
    source_uri: str,
    dsn: str | None = None,
    uploaded_by: str = "",
) -> dict[str, Any]:
    rows = _paragraph_rows(payload)
    dsn = dsn or _dsn()
    title = str(payload.get("title") or "")
    doi = str(payload.get("doi") or "").strip()
    authors = str(payload.get("authors") or "")
    year = payload.get("year") or None
    content_hash = str(payload.get("content_hash") or "")
    parse_engine = str(payload.get("parse_engine") or f"import-{source_kind}")
    with span("db.papers.connect", "db"):
        connection = pg_connection(dsn)
    with connection as conn:
        paper_id = find_existing_paper_id(
            conn,
            doi,
            paper_id,
            content_hash=content_hash,
            source_kind=source_kind,
            source_uri=source_uri,
        )
        conn.execute(
            """
            INSERT INTO papers
              (paper_id,title,doi,abstract,journal,year,authors,filename,parse_engine,total_paragraphs,acquisition,uploaded_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'fulltext',%s)
            ON CONFLICT (paper_id) DO UPDATE SET
              title=EXCLUDED.title,
              doi=EXCLUDED.doi,
              abstract=EXCLUDED.abstract,
              journal=EXCLUDED.journal,
              year=EXCLUDED.year,
              authors=EXCLUDED.authors,
              filename=EXCLUDED.filename,
              parse_engine=EXCLUDED.parse_engine,
              acquisition='fulltext',
              total_paragraphs=EXCLUDED.total_paragraphs,
              uploaded_by=COALESCE(NULLIF(EXCLUDED.uploaded_by,''), papers.uploaded_by)
            """,
            (
                paper_id,
                title,
                str(payload.get("doi") or ""),
                str(payload.get("abstract") or ""),
                str(payload.get("journal") or ""),
                year,
                authors,
                source_uri,
                parse_engine,
                len(rows),
                uploaded_by,
            ),
        )
        source_id = "src_" + hashlib.sha1(
            f"{paper_id}:{source_kind}:{source_uri}".encode()
        ).hexdigest()[:16]
        conn.execute(
            """
            INSERT INTO paper_sources
              (source_id,paper_id,source_kind,source_uri,parser,parser_version,is_primary,metadata)
            VALUES (%s,%s,%s,%s,%s,'v1',true,%s::jsonb)
            ON CONFLICT (paper_id,source_kind,source_uri) DO NOTHING
            """,
            (
                source_id,
                paper_id,
                source_kind,
                source_uri,
                "import",
                json.dumps(
                    {
                        "imported": True,
                        "content_hash": content_hash,
                        "volume": payload.get("volume") or "",
                        "issue": payload.get("issue") or "",
                        "pages": payload.get("pages") or "",
                        "metadata_warnings": payload.get("metadata_warnings") or [],
                        "metadata_errors": payload.get("metadata_errors") or [],
                    },
                    ensure_ascii=False,
                ),
            ),
        )
        conn.execute("DELETE FROM sentences WHERE paper_id=%s", (paper_id,))
        conn.execute("DELETE FROM paragraphs WHERE paper_id=%s", (paper_id,))
        for index, row in enumerate(rows, start=1):
            conn.execute(
                """
                INSERT INTO paragraphs
                  (para_id,paper_id,section_level1,section_level2,section_path,text,
                   sequence,parse_engine)
                VALUES (%s,%s,%s,%s,%s,%s,%s,'import')
                """,
                (
                    f"{paper_id}_para_{index:04d}",
                    paper_id,
                    row["section_level1"],
                    row["section_level2"],
                    row["section_path"],
                    row["text"],
                    index,
                ),
            )
        conn.commit()
    sentences = build_for_paper(paper_id=paper_id, dsn=dsn, replace=True)
    from services.papers.review import ensure_review, reset_for_rebuild

    ensure_review(paper_id, dsn or "")
    reset_for_rebuild(paper_id, dsn or "")
    return {
        "paper_id": paper_id,
        "paragraphs": len(rows),
        "sentences": sentences.get("sentences", 0),
        "source_id": source_id,
    }
