# Refactor: replace tenancy SQLite test fixture with memory provider

[OVERWRITE_ALLOW]

## Why

Tenancy is PostgreSQL-only in production. The test bootstrap still injected a
SQLite tenancy implementation.

## Impact

```text
tests/support/tenancy_memory.py added
tests/support/tenancy_sqlite.py and tenancy_sqlite_schema.py deleted
tests/__init__.py injects the memory provider and no longer imports sqlite3
tests/test_tenancy.py no longer tests SQLite schema migration
tests/test_pi_copy.py captures audits in memory
tests/support/projects_sqlite.py resolves member usernames through tenancy service
```

## Verification

```text
tenancy focused tests: 22 tests, OK (3 skipped)
local CI --skip-tests: LOCAL_CI_OK
```
