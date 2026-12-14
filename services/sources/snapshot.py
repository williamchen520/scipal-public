"""Deterministic corpus snapshot for review reproducibility."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable


def snapshot_id(items: Iterable[tuple[str, str]]) -> str:
    """Hash ``(paper_id, content_hash)`` pairs in stable order."""
    payload = "\n".join(f"{paper_id}:{content_hash or ''}" for paper_id, content_hash in sorted(items))
    return "snap_" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def build_snapshot(paper_ids: Iterable[str], conn=None) -> str:
    ids = sorted({str(value) for value in paper_ids if value})
    if not ids:
        return snapshot_id([])
    hashes: dict[str, str] = {}
    close = False
    try:
        if conn is None:
            from services.db.pg_pool import corpus_connection

            conn = corpus_connection()
            close = True
        else:
            close = False
        rows = conn.execute(
            "SELECT paper_id, COALESCE(MAX(content_hash), '') "
            "FROM paper_sources WHERE paper_id = ANY(%s) GROUP BY paper_id",
            (ids,),
        ).fetchall()
        hashes = {str(row[0]): str(row[1] or "") for row in rows}
    except Exception:  # noqa: BLE001 - snapshot must not block generation
        hashes = {}
    finally:
        if conn is not None and close:
            conn.close()
    return snapshot_id((paper_id, hashes.get(paper_id, "")) for paper_id in ids)
