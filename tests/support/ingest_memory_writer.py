"""In-memory ingest writer for tests; no SQLite database is involved."""

from __future__ import annotations


class _MemoryConnection:
    def __init__(self, writer: "MemoryIngestWriter") -> None:
        self.writer = writer
        self.rollbacks = 0
        self.closes = 0

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closes += 1


class MemoryIngestWriter:
    def __init__(self, db_path) -> None:
        self.db_path = db_path
        self.rows: list[dict] = []
        self.connections: list[_MemoryConnection] = []

    def connect(self):
        connection = _MemoryConnection(self)
        self.connections.append(connection)
        return connection

    def write(self, conn, parsed, service):
        start = len(self.rows)
        try:
            for item in parsed:
                # Mirror the real writer: paragraph iteration can fail mid-batch.
                list(item["data"].get("paragraphs") or [])
                self.rows.append(item)
        except Exception:
            del self.rows[start:]
            raise
        return len(self.rows) - start
