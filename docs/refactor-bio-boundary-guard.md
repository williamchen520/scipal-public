# Refactor: P0-2 — widen Bio boundary guard coverage

[OVERWRITE_ALLOW]

## Why

The Bio boundary gate only scanned `agent_plugins/bio`, which contains a
five-line plugin surface. Real Bio runtime, agent, route, and experiment code
was outside the gate.

## Implementation

```text
scripts/bio_boundary_guard.py
  plugin surface keeps strict import/SQL/retry/domain checks
  core Bio surfaces now scanned for:
    raw SQL against claims/arbitration/publication/harness tables
    custom retry/backoff helpers
    direct domain state calls
  core scan roots:
    services/runtime/bio_*.py
    services/runtime/scanpy_*.py
    services/agents/bio_*.py
    services/experiments/bio_*.py
    routes/bio.py
  route handlers named operation_retry are not treated as retry frameworks
tests/test_bio_boundary_guard.py
  tests for core SQL/domain violations and route retry endpoint exception
```

## Verification

```text
scripts/bio_boundary_guard.py: bio boundary OK
tests.test_bio_boundary_guard: 10 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
