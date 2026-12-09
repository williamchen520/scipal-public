"""Paper lookup by filename (PostgreSQL only)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from services.db.pg_pool import main_read_connection


def find_parsed_paper(filename: str) -> Optional[Dict[str, Any]]:
    if not filename:
        return None
    pg = main_read_connection()
    try:
        row = pg.execute(
            "SELECT paper_id, filename, title, authors, year, total_paragraphs "
            "FROM papers WHERE filename = %s "
            "ORDER BY total_paragraphs DESC NULLS LAST, created_at ASC LIMIT 1",
            (filename,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        pg.close()


def find_parsed_papers(filenames: list[str]) -> dict[str, Dict[str, Any]]:
    """Batch version of find_parsed_paper; one query for the whole directory."""
    names = [str(name) for name in filenames if str(name).strip()]
    if not names:
        return {}
    pg = main_read_connection()
    try:
        rows = pg.execute(
            "SELECT DISTINCT ON (filename) paper_id, filename, title, authors, year, total_paragraphs "
            "FROM papers WHERE filename = ANY(%s) "
            "ORDER BY filename, total_paragraphs DESC NULLS LAST, created_at ASC",
            (names,),
        ).fetchall()
        return {str(row["filename"]): dict(row) for row in rows}
    finally:
        pg.close()
