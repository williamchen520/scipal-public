"""S2 span-anchor helpers.

Read-only: resolve sentence anchors from the corpus; never rewrite text.
"""
from __future__ import annotations

import os
from typing import Any

import psycopg
from psycopg.rows import dict_row


def anchor_from_row(row: dict[str, Any]) -> dict[str, Any]:
    page = row.get("page")
    bbox = row.get("bbox")
    char_start = row.get("char_start")
    char_end = row.get("char_end")
    has_page = page is not None
    has_bbox = bool(bbox)
    has_chars = char_start is not None and char_end is not None
    complete = has_page or has_bbox or has_chars
    return {
        "sentence_id": row.get("sentence_id"),
        "para_id": row.get("para_id"),
        "paper_id": row.get("paper_id"),
        "page": page,
        "bbox": bbox,
        "char_start": char_start,
        "char_end": char_end,
        "status": "complete" if complete else "missing",
    }


def corpus_dsn() -> str:
    return (
        os.environ.get("SCIPAL_PG_CORPUS_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_OWNER_DSN", "").strip()
    )


def resolve_anchors(sentence_ids: list[str], dsn: str = "") -> dict[str, dict[str, Any]]:
    ids = [value for value in sentence_ids if value]
    if not ids:
        return {}
    dsn = dsn or corpus_dsn()
    if not dsn:
        return {}
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        rows = conn.execute(
            "SELECT sentence_id, para_id, paper_id, page, bbox, char_start, char_end "
            "FROM sentences WHERE sentence_id = ANY(%s)",
            (ids,),
        ).fetchall()
    return {str(row["sentence_id"]): anchor_from_row(dict(row)) for row in rows}


def attach_anchors(rows: list[dict[str, Any]], dsn: str = "") -> list[dict[str, Any]]:
    sentence_ids = [
        str(row.get("node_id") or "")
        for row in rows
        if str(row.get("node_type") or "") == "sentence"
    ]
    anchors = resolve_anchors(sentence_ids, dsn)
    for row in rows:
        row["anchor"] = anchors.get(str(row.get("node_id") or ""))
    return rows
