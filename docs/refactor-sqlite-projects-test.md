# Refactor: replace projects SQLite fixture with memory provider

[OVERWRITE_ALLOW]

## Why

Projects are served by `services.projects` with PostgreSQL in production. The
test suite still used a SQLite project implementation and a SQLite tenancy
mirror.

## Impact

```text
tests/support/projects_memory.py added
tests/support/projects_sqlite.py deleted
tests use MemoryProjects instead of SqliteProjects
projects_memory resolves project membership through tenancy service
experiments_sqlite resolves project access through projects_memory
test_pi_copy uses in-memory project data-class updates and audit capture
```

## Verification

```text
project/experiment focused tests: 24 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
