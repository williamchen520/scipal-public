# Refactor: make DatabaseWriter PostgreSQL-only

[OVERWRITE_ALLOW]

## Why

`DatabaseWriter` still carried the legacy SQLite insert path and SQLite
provenance helper. The runtime is PostgreSQL-only.

## Impact

```text
build_db/db_writer.py
  insert_paper writes through services.papers.pg_writes
  supplementary methods delegate to pg_writes
  removed SQLite connection, insert and provenance helpers
tests/test_parse_pipeline.py
  removed SQLite provenance test
```

## Verification

```text
tests.test_db_writer_pg_only + tests.test_parse_pipeline: 7 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
