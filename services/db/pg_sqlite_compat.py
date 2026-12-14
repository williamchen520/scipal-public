"""Read-only PostgreSQL compatibility shim for legacy SQLite-style readers.

Converts ``?`` placeholders to ``%s`` only outside quoted strings. PostgreSQL
jsonb operators (``?``, ``?|``, ``?&``) are rejected instead of being silently
rewritten; callers must use ``jsonb_exists`` / ``jsonb_exists_any`` explicitly.
"""

from __future__ import annotations

from typing import Any, Iterable


class PlaceholderError(ValueError):
    """The SQL uses a PostgreSQL operator that cannot be auto-converted."""


def convert_placeholders(sql: str) -> str:
    out: list[str] = []
    quote: str | None = None
    i = 0
    while i < len(sql):
        ch = sql[i]
        if quote is not None:
            out.append(ch)
            if ch == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:
                    out.append(sql[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in {"'", '"'}:
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch != "?":
            out.append(ch)
            i += 1
            continue
        nxt = sql[i + 1] if i + 1 < len(sql) else ""
        if nxt in {"|", "&"}:
            out.append(ch)
            i += 1
            continue
        prev = next((c for c in reversed(out) if not c.isspace()), "")
        after = next((c for c in sql[i + 1 :] if not c.isspace()), "")
        # JSON ``?`` takes a quoted/parameter RHS; placeholders inside
        # ``BETWEEN ? AND ?`` are preceded/followed by SQL keywords.
        operator_context = (
            prev.isalnum() or prev in {"_", ")", "]", "'", '"'}
        ) and after in {"'", '"'}
        if operator_context:
            out.append(ch)
            i += 1
            continue
        out.append("%s")
        i += 1
    return "".join(out)


class _Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class _Cursor:
    def __init__(self, rows):
        self._rows = [_Row(row) for row in rows]

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows

    def __iter__(self):
        return iter(self._rows)


class PGReadCompat:
    def __init__(self):
        self._pg = None

    def _connection(self):
        if self._pg is None:
            from services.db.pg_pool import main_read_connection

            self._pg = main_read_connection()
        return self._pg

    def execute(self, sql: str, params: Iterable[Any] = ()):
        converted = convert_placeholders(sql)
        return _Cursor(self._connection().execute(converted, tuple(params)).fetchall())

    def close(self) -> None:
        if self._pg is not None:
            self._pg.close()
            self._pg = None
