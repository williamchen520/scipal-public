"""Quarantine for source records that fail evidence gates."""

from __future__ import annotations

import json
import os

import psycopg

from .gate import GateResult
from .records import SourceRecord


class QuarantineStore:
    def __init__(self, dsn: str | None = None, conn=None):
        self.dsn = dsn or os.environ.get("SCIPAL_PG_OWNER_DSN", "")
        self._conn = conn

    def _connection(self):
        if self._conn is not None:
            return self._conn
        if not self.dsn:
            raise RuntimeError("SCIPAL_PG_OWNER_DSN is required")
        from services.db.pg_pool import pg_connection

        return pg_connection(self.dsn)

    def add(self, record: SourceRecord, result: GateResult) -> None:
        if result.decision == "accept":
            return
        conn = self._connection()
        try:
            conn.execute(
                """
                INSERT INTO source_quarantine
                    (source, source_id, raw_hash, reasons, record_json, created_at, resolved)
                VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, now(), false)
                ON CONFLICT (source, source_id, raw_hash) DO UPDATE SET
                    reasons = EXCLUDED.reasons,
                    record_json = EXCLUDED.record_json
                """,
                (
                    record.source,
                    record.source_id,
                    record.raw_hash,
                    json.dumps(result.reasons, ensure_ascii=False),
                    json.dumps(record.to_row(), ensure_ascii=False, default=str),
                ),
            )
            if self._conn is None:
                conn.commit()
        finally:
            if self._conn is None:
                conn.close()
