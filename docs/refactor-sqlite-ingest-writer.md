# Refactor: remove SQLite ingest writer

[OVERWRITE_ALLOW]

## Why

SQLite is no longer a supported runtime or test backend. The ingest writer
removal deletes `_write_batch_sqlite` and the SQLite test writer, replacing
the test harness with an in-memory writer.

## Impact

```text
services/search/ingest.py
  removes the SQLite batch-write function
  PostgreSQL remains the production writer

tests/support/ingest_memory_writer.py
  test-only in-memory implementation

tests/support/ingest_sqlite_writer.py
  deleted
```

## Verification

```text
tests.test_ingest: 10 tests, OK
tests.test_ingest_inline_queue + tests.test_ingest_pg_only: OK
local CI --skip-tests: LOCAL_CI_OK
```
