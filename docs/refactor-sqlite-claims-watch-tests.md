# Refactor: retire SQLite claims/watch test suites

[OVERWRITE_ALLOW]

## Why

Claims and watch have PostgreSQL tests and PostgreSQL-backed production
services. Their remaining SQLite suites tested only the retired SQLite
repository/schema.

## Impact

```text
deleted tests/test_claim_pilot.py
deleted tests/test_watch.py
deleted tests/test_watch_routes.py
deleted tests/test_watch_scheduler.py
deleted tests/support_sqlite_claims.py
deleted tests/support_sqlite_watch_repo.py
deleted tests/support/claim_pilot_schema.py
deleted tests/support/watch_schema.py
```

PostgreSQL claim/watch tests remain in the suite.

## Verification

```text
full local gate: LOCAL_MERGE_GATE_OK
```
