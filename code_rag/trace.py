"""Bounded code graph traversal (read-only)."""

from __future__ import annotations

import os
from collections import deque
from typing import Any

from code_rag.db import connection


def _dsn() -> str:
    value = os.environ.get("SCIPAL_CODE_READ_DSN") or os.environ.get("SCIPAL_CODE_DSN", "")
    if not value:
        raise SystemExit("SCIPAL_CODE_READ_DSN or SCIPAL_CODE_DSN is required")
    return value


def trace(
    *,
    unit_id: str,
    library_id: str,
    direction: str = "both",
    max_hops: int = 2,
    max_nodes: int = 30,
    dsn: str | None = None,
) -> dict[str, Any]:
    if direction not in {"out", "in", "both"}:
        raise ValueError("direction must be out, in, or both")
    max_hops = max(1, min(int(max_hops), 3))
    max_nodes = max(1, min(int(max_nodes), 50))
    dsn = dsn or _dsn()
    with connection(dsn) as conn:
        start_row = conn.execute(
            "SELECT snapshot_id FROM code_rag.code_units "
            "WHERE unit_id=%s AND library_id=%s",
            (unit_id, library_id),
        ).fetchone()
        if not start_row:
            return {
                "library_id": library_id,
                "start": unit_id,
                "max_hops": max_hops,
                "nodes": [],
                "edges": [],
                "truncated": False,
                "error": "unit not found",
            }
        snapshot_id = start_row["snapshot_id"]
        rows = conn.execute(
            "SELECT e.src_unit_id, e.dst_unit_id, e.relation, e.confidence "
            "FROM code_rag.code_edges e "
            "JOIN code_rag.code_units s ON s.unit_id=e.src_unit_id "
            "JOIN code_rag.code_units d ON d.unit_id=e.dst_unit_id "
            "WHERE e.library_id=%s AND s.snapshot_id=%s AND d.snapshot_id=%s "
            "LIMIT 20000",
            (library_id, snapshot_id, snapshot_id),
        ).fetchall()

    adjacency: dict[str, list[tuple[str, str, str]]] = {}
    for edge_row in rows:
        src = edge_row["src_unit_id"]
        dst = edge_row["dst_unit_id"]
        relation = edge_row["relation"]
        confidence = edge_row["confidence"]
        if direction in {"out", "both"}:
            adjacency.setdefault(src, []).append((dst, relation, "out"))
        if direction in {"in", "both"}:
            adjacency.setdefault(dst, []).append((src, relation, "in"))

    visited = {unit_id}
    paths = []
    seen_edges = set()
    queue = deque([(unit_id, [unit_id], [])])
    while queue and len(visited) < max_nodes:
        current, path, edges = queue.popleft()
        if len(path) > max_hops:
            continue
        for neighbor, relation, direction_value in adjacency.get(current, []):
            edge = {"src": current, "dst": neighbor, "relation": relation, "direction": direction_value}
            if neighbor not in visited:
                visited.add(neighbor)
                paths.append(edge)
                queue.append((neighbor, path + [neighbor], edges + [edge]))
            elif (current, neighbor, relation, direction_value) not in seen_edges:
                seen_edges.add((current, neighbor, relation, direction_value))
                paths.append(edge)
            if len(visited) >= max_nodes:
                break

    known = {item for item in visited if not item.startswith("unresolved:")}
    nodes = []
    if known:
        with connection(dsn) as conn:
            rows = conn.execute(
                "SELECT u.unit_id, u.symbol_name, u.unit_type, u.start_line, u.end_line, f.path "
                "FROM code_rag.code_units u JOIN code_rag.code_files f ON f.file_id=u.file_id "
                "WHERE u.unit_id = ANY(%s) AND u.library_id=%s",
                (list(known), library_id),
            ).fetchall()
            nodes = [
                {
                    "unit_id": row["unit_id"],
                    "symbol_name": row["symbol_name"],
                    "unit_type": row["unit_type"],
                    "start_line": row["start_line"],
                    "end_line": row["end_line"],
                    "path": row["path"],
                }
                for row in rows
            ]
    return {
        "library_id": library_id,
        "start": unit_id,
        "max_hops": max_hops,
        "nodes": nodes,
        "edges": paths[:max_nodes * 2],
        "truncated": len(visited) >= max_nodes,
    }
