# Refactor: remove SQLite retraction flag fallback

[OVERWRITE_ALLOW]

## Why

Retraction flags are PostgreSQL state. Keeping a SQLite write/query branch
preserves an unsupported runtime path.

## Impact

```text
services/trust/retraction.py
  flag_paper / flags_for_papers are PostgreSQL-only
  removed sqlite3 import and SQLite branch

scripts/check_retractions.py
  no SQLite connection

tests/test_retraction*.py
  PG fake instead of SQLite temp DB
```

## Verification

```text
tests.test_retraction + tests.test_retraction_flag + tests.test_lifecycle_cron: 6 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
