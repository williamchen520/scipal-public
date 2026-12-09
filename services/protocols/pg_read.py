"""PostgreSQL read adapter for protocols (G3.10e2a)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from services.db.pg_pool import core_connection


def list_protocols(limit: int = 50, offset: int = 0, query: str = "", workspace_id: str | None = None) -> List[Dict[str, Any]]:
    where = ""
    params: list = []
    text = str(query or "").strip()
    clauses = []
    if text:
        clauses.append("(p.title ILIKE %s OR p.doi ILIKE %s)")
        params.extend([f"%{text}%", f"%{text}%"])
    if workspace_id:
        clauses.append("p.workspace_id = %s")
        params.append(workspace_id)
    if clauses:
        where = "WHERE " + " AND ".join(clauses)
    params.extend([max(1, limit), max(0, offset)])
    pg = core_connection()
    try:
        rows = pg.execute(
            f"""
            SELECT p.protocol_id, p.title, p.doi, p.version, p.url, p.fetched_at,
                   COALESCE(s.steps, 0) AS steps
            FROM protocol_imports p
            LEFT JOIN (
                SELECT protocol_id, COUNT(*) AS steps
                FROM protocol_steps GROUP BY protocol_id
            ) s ON s.protocol_id = p.protocol_id
            {where}
            ORDER BY p.fetched_at DESC LIMIT %s OFFSET %s
            """,
            params,
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        pg.close()


def count_protocols(query: str = "", workspace_id: str | None = None) -> int:
    text = str(query or "").strip()
    pg = core_connection()
    try:
        clauses = []
        params: list = []
        if text:
            clauses.append("(title ILIKE %s OR doi ILIKE %s)")
            params.extend([f"%{text}%", f"%{text}%"])
        if workspace_id:
            clauses.append("workspace_id = %s")
            params.append(workspace_id)
        sql = "SELECT COUNT(*) AS n FROM protocol_imports"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        row = pg.execute(sql, tuple(params)).fetchone()
        return int(row["n"])
    finally:
        pg.close()


def get_protocol(protocol_id: str, workspace_id: str | None = None) -> Optional[Dict[str, Any]]:
    pg = core_connection()
    try:
        sql = "SELECT * FROM protocol_imports WHERE protocol_id = %s"
        params: list = [protocol_id]
        if workspace_id:
            sql += " AND workspace_id = %s"
            params.append(workspace_id)
        row = pg.execute(sql, tuple(params)).fetchone()
        if row is None:
            return None
        record = dict(row)
        record["steps"] = [
            {
                **dict(step),
                "reagents": json.loads(step.get("reagents_json") or "[]"),
            }
            for step in pg.execute(
                "SELECT * FROM protocol_steps WHERE protocol_id = %s ORDER BY ordinal LIMIT 1000",
                (protocol_id,),
            ).fetchall()
        ]
        record.pop("raw_json", None)
        return record
    finally:
        pg.close()
