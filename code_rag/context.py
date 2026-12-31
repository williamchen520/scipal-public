"""Build a C3 evidence package for one code unit."""

from __future__ import annotations

import argparse
import ast
import json
import os
from pathlib import Path
from typing import Any

from code_rag.db import connection


def parse_imports(text: str) -> list[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    lines = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            line = ast.get_source_segment(text, node)
            if line:
                lines.append(line.strip())
    return lines


def build_context(
    *,
    unit_id: str,
    library_id: str,
    dsn: str | None = None,
    max_neighbors: int = 10,
    direction: str = "out",
    max_tokens: int = 4000,
) -> dict[str, Any]:
    if direction not in {"out", "in", "both"}:
        raise ValueError("direction must be out, in, or both")
    dsn = dsn or os.environ.get("SCIPAL_CODE_READ_DSN") or os.environ.get("SCIPAL_CODE_DSN", "")
    if not dsn:
        raise SystemExit("SCIPAL_CODE_READ_DSN is required")
    with connection(dsn) as conn:
        row = conn.execute(
            """
            SELECT u.unit_id,u.symbol_name,u.unit_type,f.path,u.start_line,u.end_line,
                   f.file_id,f.content_hash,s.snapshot_id,s.source_id,s.commit_sha,
                   s.ref,s.package_version,u.text
            FROM code_rag.code_units u
            JOIN code_rag.code_files f ON f.file_id=u.file_id
            JOIN code_rag.code_snapshots s ON s.snapshot_id=u.snapshot_id
            WHERE u.unit_id=%s AND u.library_id=%s
            """,
            (unit_id, library_id),
        ).fetchone()
        if not row:
            raise ValueError("unit not found")
        file_row = conn.execute(
            "SELECT unit_id,text FROM code_rag.code_units "
            "WHERE library_id=%s AND snapshot_id=%s AND file_id=%s AND unit_type='file' "
            "ORDER BY unit_id LIMIT 1",
            (library_id, row["snapshot_id"], row["file_id"]),
        ).fetchone()
        imports = parse_imports(file_row["text"] if file_row else "")
        if direction == "out":
            edge_where = "src_unit_id=%s"
            edge_params = (library_id, unit_id, max_neighbors * 2)
        elif direction == "in":
            edge_where = "dst_unit_id=%s"
            edge_params = (library_id, unit_id, max_neighbors * 2)
        else:
            edge_where = "(src_unit_id=%s OR dst_unit_id=%s)"
            edge_params = (library_id, unit_id, unit_id, max_neighbors * 2)
        edges = conn.execute(
            f"SELECT src_unit_id,dst_unit_id,relation FROM code_rag.code_edges "
            f"WHERE library_id=%s AND {edge_where} LIMIT %s",
            edge_params,
        ).fetchall()
        neighbor_ids = []
        for edge_row in edges:
            src = edge_row["src_unit_id"]
            dst = edge_row["dst_unit_id"]
            other = dst if src == unit_id else src
            if other.startswith("unresolved:") or other in neighbor_ids:
                continue
            neighbor_ids.append(other)
            if len(neighbor_ids) >= max_neighbors:
                break
        neighbors = []
        if neighbor_ids:
            for n in conn.execute(
                "SELECT u.unit_id,u.symbol_name,u.unit_type,f.path,u.start_line,u.end_line,u.text "
                "FROM code_rag.code_units u JOIN code_rag.code_files f ON f.file_id=u.file_id "
                "WHERE u.unit_id = ANY(%s) AND u.library_id=%s",
                (neighbor_ids, library_id),
            ).fetchall():
                neighbors.append(
                    {"unit_id": n["unit_id"], "symbol_name": n["symbol_name"], "unit_type": n["unit_type"], "path": n["path"], "start_line": n["start_line"], "end_line": n["end_line"], "snippet": (n["text"] or "")[:1000]}
                )
    result = {
        "library_id": library_id,
        "unit": {
            "unit_id": row["unit_id"],
            "symbol_name": row["symbol_name"],
            "unit_type": row["unit_type"],
            "path": row["path"],
            "start_line": row["start_line"],
            "end_line": row["end_line"],
            "ref": row["ref"] or row["package_version"] or "",
            "file_id": row["file_id"],
            "snapshot_id": row["snapshot_id"],
            "source_id": row["source_id"],
            "commit_sha": row["commit_sha"] or "",
            "package_version": row["package_version"] or "",
            "content_hash": row["content_hash"] or "",
            "full_file_available": bool(file_row),
            "full_file_unit_id": file_row["unit_id"] if file_row else "",
        },
        "direction": direction,
        "max_tokens": max(200, min(int(max_tokens), 20000)),
        "imports": imports,
        "neighbors": neighbors,
        "target_text": (row["text"] or "")[:4000],
        "edges": [{"src": e["src_unit_id"], "dst": e["dst_unit_id"], "relation": e["relation"]} for e in edges],
    }
    def estimate() -> int:
        payload = json.dumps(result, ensure_ascii=False)
        return max(1, len(payload) // 4)
    while result["neighbors"] and estimate() > result["max_tokens"]:
        result["neighbors"].pop()
    if estimate() > result["max_tokens"]:
        result["target_text"] = result["target_text"][: max(200, result["max_tokens"] * 3)]
    while result["imports"] and estimate() > result["max_tokens"]:
        result["imports"].pop()
    if estimate() > result["max_tokens"]:
        result["target_text"] = ""
        result["edges"] = []
    result["tokens_est"] = estimate()
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("unit_id")
    parser.add_argument("--library-id", required=True)
    parser.add_argument("--dsn", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = build_context(unit_id=args.unit_id, library_id=args.library_id, dsn=args.dsn or None)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
