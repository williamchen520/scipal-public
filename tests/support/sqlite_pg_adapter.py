"""Test-only adapter: run PostgreSQL-style queries against a SQLite fixture."""

from __future__ import annotations


class SQLitePGAdapter:
    def __init__(self, conn) -> None:
        self.conn = conn

    def execute(self, sql, params=()):
        return self.conn.execute(sql.replace("%s", "?"), params)

    def close(self) -> None:
        self.conn.close()
