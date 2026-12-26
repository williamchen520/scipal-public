# Refactor: T9 test-run cleanup

[OVERWRITE_ALLOW]

## Why

The repository had a legacy shell self-test runner and a guarded unittest
runner that bypassed the canonical T2 runner.

## Implementation

```text
scripts/run_tests_guarded.py
  now a thin stop-loss wrapper around scripts/run_tests.py

scripts/run_tests.sh
  removed (legacy module self-test path)

docs/testing/README.md
  canonical test-run handbook

CONTRIBUTING.md / docs/协作规范.md
  point to canonical runner

docs/sdd/FLAKY.md
  align flaky history description with T6/T7
```

## Verification

```text
default runner remains 2798 tests, skipped=0
guarded wrapper delegates to canonical runner
```
