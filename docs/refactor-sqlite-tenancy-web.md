# Refactor: remove dead SQLite tenancy scoping helper

[OVERWRITE_ALLOW]

## Why

`ensure_workspace_scoping` was an unused SQLite-only legacy helper. Removing
it removes sqlite_master/PRAGMA scoping SQL from the request web module.

## Impact

```text
services/tenancy/web.py
  removed ensure_workspace_scoping
  removed sqlite3 import
  resolve_workspace remains unchanged
```

## Verification

```text
tests.test_principal + tests.test_tenancy: 18 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
