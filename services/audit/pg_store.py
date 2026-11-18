"""PostgreSQL storage for audit ledgers (Q5, phase 1)."""

from __future__ import annotations

import json
from typing import Any

from services.db.pg_pool import core_connection


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def save_ledger(ledger: dict[str, Any]) -> None:
    with core_connection() as conn:
        conn.execute(
            """
            INSERT INTO audit_ledger
              (answer_id, chain_id, parent_answer_id, revision, query, answer_text,
               answer_text_hash, config_id, corpus_snapshot_id, payload)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (answer_id) DO NOTHING
            """,
            (
                ledger.get("answer_id", ""),
                ledger.get("chain_id") or ledger.get("answer_id", ""),
                ledger.get("parent_answer_id", ""),
                int(ledger.get("revision") or 1),
                ledger.get("query", ""),
                ledger.get("answer", ""),
                ledger.get("answer_text_hash", ""),
                ledger.get("config_id", ""),
                ledger.get("corpus_snapshot_id", ""),
                _json(ledger),
            ),
        )


def list_ledgers(limit: int = 50) -> list[dict[str, Any]]:
    with core_connection() as conn:
        rows = conn.execute(
            """
            SELECT answer_id, created_at, query, config_id, corpus_snapshot_id,
                   payload->'summary' AS summary
            FROM audit_ledger
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (max(1, min(limit, 1000)),),
        ).fetchall()
    return [
        {
            "answer_id": row["answer_id"],
            "created_at": row["created_at"].isoformat() if row.get("created_at") else "",
            "query": row["query"],
            "config_id": row["config_id"],
            "corpus_snapshot_id": row["corpus_snapshot_id"],
            "summary": row.get("summary") or {},
        }
        for row in rows
    ]


def get_ledger(answer_id: str) -> dict[str, Any] | None:
    with core_connection() as conn:
        row = conn.execute(
            "SELECT payload FROM audit_ledger WHERE answer_id = %s",
            (answer_id,),
        ).fetchone()
    if not row:
        return None
    payload = row["payload"]
    return payload if isinstance(payload, dict) else json.loads(payload)
