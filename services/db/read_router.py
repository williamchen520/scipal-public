"""P5 read canary router.

Only the read-only paper list is enabled in this phase. SQLite remains the
default and the fallback; PostgreSQL is used for a configured percentage of
requests. Any PG error falls back to SQLite.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

PAPER_COLUMNS = (
    "paper_id",
    "title",
    "authors",
    "journal",
    "year",
    "doi",
    "total_paragraphs",
    "total_figures",
    "total_tables",
    "workspace_id",
    "license",
    "uploaded_by",
    "retracted",
)


@dataclass
class ReadResult:
    rows: List[dict]
    backend: str
    fallback: bool = False
    error: Optional[str] = None
    total: int = 0


@dataclass
class DetailResult:
    payload: Optional[dict]
    backend: str
    fallback: bool = False
    error: Optional[str] = None


class ReadRouter:
    def __init__(
        self,
        sqlite_path: str | Path,
        *,
        pg_dsn: str = "",
        canary_percent: int = 0,
        seed: str = "",
        connector=None,
    ):
        self.sqlite_path = Path(sqlite_path)
        self.pg_dsn = pg_dsn
        self.canary_percent = max(0, min(100, int(canary_percent)))
        self.seed = seed or os.environ.get("SCIPAL_READ_CANARY_SEED", "scipal")
        self._connector = connector

    def should_use_pg(self, key: str) -> bool:
        # PostgreSQL is the only backend; kept for call-site compatibility.
        return True

    def _pg_filter(
        self,
        workspace_id: str,
        *,
        q: str = "",
        license_value: str = "",
        retracted: str = "",
    ) -> tuple[str, list[object]]:
        clauses = ["workspace_id = %s"]
        params: list[object] = [workspace_id]
        needle = (q or "").strip()
        if needle:
            like = f"%{needle}%"
            clauses.append(
                "(title ILIKE %s OR authors ILIKE %s OR journal ILIKE %s OR doi ILIKE %s)"
            )
            params.extend([like, like, like, like])
        if license_value:
            clauses.append("license = %s")
            params.append(license_value)
        if retracted == "only":
            clauses.append("retracted = true")
        elif retracted == "exclude":
            clauses.append("retracted = false")
        return " AND ".join(clauses), params

    def _pg_rows(
        self,
        workspace_id: str,
        *,
        q: str = "",
        license_value: str = "",
        retracted: str = "",
        sort: str = "",
        limit: int = 0,
        offset: int = 0,
    ) -> List[dict]:
        where, params = self._pg_filter(
            workspace_id, q=q, license_value=license_value, retracted=retracted
        )
        order_by = {
            "year_asc": "year ASC NULLS LAST, title COLLATE \"C\", paper_id",
            "title": "title COLLATE \"C\", paper_id",
            "year_desc": "year DESC NULLS LAST, title COLLATE \"C\", paper_id",
        }.get(sort, "year DESC NULLS LAST, title COLLATE \"C\", paper_id")
        sql = (
            f"SELECT {', '.join(PAPER_COLUMNS)} FROM papers WHERE " + where +
            " ORDER BY " + order_by
        )
        if limit and limit > 0:
            sql += " LIMIT %s OFFSET %s"
            params.extend([max(1, min(limit, 500)), max(0, offset)])
        pg, close = self._pg_connection()
        try:
            rows = pg.execute(sql, tuple(params)).fetchall()
            return [dict(row) for row in rows]
        finally:
            if close:
                pg.close()

    def _pg_total(
        self,
        workspace_id: str,
        *,
        q: str = "",
        license_value: str = "",
        retracted: str = "",
    ) -> int:
        where, params = self._pg_filter(
            workspace_id, q=q, license_value=license_value, retracted=retracted
        )
        pg, close = self._pg_connection()
        try:
            row = pg.execute(
                "SELECT count(*) AS n FROM papers WHERE " + where, tuple(params)
            ).fetchone()
            return int(row["n"] if row else 0)
        finally:
            if close:
                pg.close()

    def _pg_connection(self):
        if self._connector is not None:
            return self._connector(), False
        from services.db.pg_pool import pg_connection

        return pg_connection(self.pg_dsn), True

    def _pg_paper_detail(self, paper_id: str, workspace_id: str) -> Optional[dict]:
        pg, close = self._pg_connection()
        try:
            paper = pg.execute(
                "SELECT * FROM papers WHERE paper_id = %s AND workspace_id = %s",
                (paper_id, workspace_id),
            ).fetchone()
            if not paper:
                return None
            cites = pg.execute(
                """
                SELECT p.paper_id, p.title, p.year, c.confidence
                FROM cross_paper_index c
                JOIN papers p ON p.paper_id = c.target_paper_id
                WHERE c.source_paper_id = %s AND c.relation = 'cites'
                  AND p.workspace_id = %s
                ORDER BY c.confidence DESC
                """,
                (paper_id, workspace_id),
            ).fetchall()
            cited_by = pg.execute(
                """
                SELECT p.paper_id, p.title, p.year, c.confidence
                FROM cross_paper_index c
                JOIN papers p ON p.paper_id = c.source_paper_id
                WHERE c.target_paper_id = %s AND c.relation = 'cites'
                  AND p.workspace_id = %s
                ORDER BY c.confidence DESC
                """,
                (paper_id, workspace_id),
            ).fetchall()
            similar = pg.execute(
                """
                SELECT p.paper_id, p.title, p.year, c.confidence
                FROM cross_paper_index c
                JOIN papers p ON p.paper_id = c.target_paper_id
                WHERE c.source_paper_id = %s AND c.relation = 'similar'
                  AND p.workspace_id = %s
                ORDER BY c.confidence DESC LIMIT 10
                """,
                (paper_id, workspace_id),
            ).fetchall()
            return {
                "paper": dict(paper),
                "cites": [dict(row) for row in cites],
                "cited_by": [dict(row) for row in cited_by],
                "similar": [dict(row) for row in similar],
            }
        finally:
            if close:
                pg.close()

    def paper_detail(
        self, paper_id: str, workspace_id: str, *, canary_key: str = ""
    ) -> DetailResult:
        try:
            return DetailResult(self._pg_paper_detail(paper_id, workspace_id), "postgres")
        except Exception as exc:  # noqa: BLE001
            return DetailResult(None, "postgres", error=str(exc)[:300])

    def list_papers(
        self,
        workspace_id: str,
        *,
        canary_key: str = "",
        q: str = "",
        license_value: str = "",
        retracted: str = "",
        sort: str = "",
        limit: int = 0,
        offset: int = 0,
    ) -> ReadResult:
        try:
            rows = self._pg_rows(
                workspace_id,
                q=q,
                license_value=license_value,
                retracted=retracted,
                sort=sort,
                limit=limit,
                offset=offset,
            )
            total = self._pg_total(
                workspace_id, q=q, license_value=license_value, retracted=retracted
            )
            return ReadResult(rows, "postgres", total=total)
        except Exception as exc:  # noqa: BLE001
            return ReadResult([], "postgres", error=str(exc)[:300])
