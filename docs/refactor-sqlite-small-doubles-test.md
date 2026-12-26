# Refactor: replace small SQLite test doubles with memory implementations

[OVERWRITE_ALLOW]

## Why

PaperStore and ReferenceLibrary test doubles still opened SQLite files, while
the production interfaces are PostgreSQL-backed.

## Impact

```text
tests/support/paper_memory.py added
tests/support/reference_memory.py added
tests/support_sqlite_paper_store.py deleted
tests/support_sqlite_reference_library.py deleted
paper route tests register papers in memory
reference tests use MemoryReferenceLibrary
```

## Verification

```text
paper/reference focused tests: 29 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
