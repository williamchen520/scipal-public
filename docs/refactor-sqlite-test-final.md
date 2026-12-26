# Refactor: remove final SQLite test fixtures

[OVERWRITE_ALLOW]

## Why

The last route tests used SQLite only to seed paper rows, while the route
already used injected/test doubles. The context tests used a SQLite adapter
only as a query connection.

## Impact

```text
test_papers_downloads_routes.py: route lookup uses an in-memory dict
test_pdf_signed.py: removes SQLite paper seed
test_trace_routes.py: removes unused SQLite SQL fixture
test_system_routes.py: removes SQLite DB fixture
test_tenancy_scoping.py: allowed_paper_ids uses an in-memory workspace map
test_papers_routes.py: removes SQLite paper seed
test_context_expander.py / test_tree_context.py:
  use tests/support/context_conn.py in-memory query connection
```

## Verification

```text
tests SQLite references: 0
tests route/context focused tests: OK
local CI --skip-tests: LOCAL_CI_OK
scripts/audit_sqlite.py now scans tests and build_db too
```
