# Refactor: replace experiments SQLite fixture with memory provider

[OVERWRITE_ALLOW]

## Why

Experiments are PostgreSQL-backed in production. The test fixture still used
SQLite tables and a SQLite protocol table.

## Impact

```text
tests/support/experiments_memory.py added
tests/support/protocol_memory.py added
tests/support/experiments_sqlite.py deleted
tests/__init__.py injects the memory experiment provider
experiment route tests register protocols in memory
test_experiments_access captures tenancy audit in memory
```

## Verification

```text
experiment/project focused tests: 24 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
