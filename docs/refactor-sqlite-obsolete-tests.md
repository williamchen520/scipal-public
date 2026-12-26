# Refactor: retire obsolete SQLite-only route suites

[OVERWRITE_ALLOW]

## Why

These suites were already marked obsolete/legacy and tested SQLite fixtures:

```text
test_multiuser_e2e: skipped with "papers route is PostgreSQL-only; SQLite fixture is obsolete"
test_papers_isolation: same obsolete SQLite fixture
test_evidence_routes: skipped when PostgreSQL DSN is configured (legacy fixture)
```

## Impact

```text
deleted tests/test_evidence_routes.py
deleted tests/test_multiuser_e2e.py
deleted tests/test_papers_isolation.py
```

PostgreSQL route/PG test suites remain.

## Verification

```text
full local gate: LOCAL_MERGE_GATE_OK
```
