# sql_guard: allow-file
#!/usr/bin/env python3
"""Apply a PG migration file as one server-parsed script.

Splitting on semicolons breaks PL/pgSQL bodies and explicit transaction
boundaries. Postgres parses the whole file; keep it intact.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

# Kept for callers that import this legacy marker; the executor no longer splits.
SKIP = {"BEGIN", "COMMIT"}


def statements(sql: str) -> list[str]:
    """Return the migration as one script; never split on semicolons."""
    # Some historical migrations contain UTF-8 BOMs, including mid-file BOMs
    # from files that were concatenated. PostgreSQL treats U+FEFF as a syntax
    # error, so remove it before sending the script.
    sql = sql.replace("\ufeff", "")
    # sql_guard markers are tooling comments, not valid PostgreSQL comments.
    text = re.sub(r"^\s*#\s*sql_guard[^\n]*\n?", "", sql, flags=re.MULTILINE).strip()
    return [text] if text else []


_DELETE = re.compile(r"\bDELETE\s+FROM\b(?:(?!;).)*?(?:;|$)", re.IGNORECASE | re.DOTALL)


def destructive(sql: str) -> list[str]:
    """Return destructive statements that need explicit human confirmation."""
    found: list[str] = []
    upper = sql.upper()
    if re.search(r"\bDROP\s+TABLE\b", upper):
        found.append("DROP TABLE")
    if re.search(r"\bTRUNCATE\b", upper):
        found.append("TRUNCATE")
    for match in _DELETE.finditer(sql):
        if "WHERE" not in match.group(0).upper():
            found.append("DELETE without WHERE")
            break
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql", required=True)
    parser.add_argument("--pg-dsn", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--allow-destructive", action="store_true")
    args = parser.parse_args()
    parts = statements(Path(args.sql).read_text(encoding="utf-8-sig"))
    risks = destructive(parts[0]) if parts else []
    print(f"statements={len(parts)} apply={args.apply} destructive={risks or 'none'}")
    if risks and not args.allow_destructive:
        print("refusing destructive migration; pass --allow-destructive after human review")
        return 2
    if not args.apply:
        for part in parts:
            print(part.splitlines()[0])
        return 0
    import psycopg

    with psycopg.connect(args.pg_dsn) as pg:
        for part in parts:
            pg.execute(part)
        pg.commit()
    print("applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
