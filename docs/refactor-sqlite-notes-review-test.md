# Refactor: replace notes and review SQLite doubles

[OVERWRITE_ALLOW]

## Why

The notes service and the review repository are PostgreSQL-backed in
production. Their test doubles still created SQLite files.

## Impact

```text
tests/support/notes_memory.py added
tests/support/review_memory.py added
tests/support_sqlite_notes.py deleted
tests/support_sqlite_review_repository.py deleted
notes route tests register papers in memory
review tests use MemoryReviewRepository
removed SQLite-only review repository schema test
```

## Verification

```text
notes/review focused tests: 59 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
