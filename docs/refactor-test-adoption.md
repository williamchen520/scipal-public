# Refactor: T7 local/CI adoption

[OVERWRITE_ALLOW]

## Why

T2-T6 created runner, isolation, env-suite, and observability primitives, but
CI still called the older runner path and there was no affected-test fast path.

## Implementation

```text
scripts/run_tests.py
  --modules module filter

scripts/test_runner_worker.py
  module-filtered discovery

scripts/select_tests.py
  direct import/test-file selection
  conservative full-suite fallback
  --json / --run

.github/workflows/pr.yml
  new runner with --lock and log
  test_observability step
  upload log/history/slow/flaky artifacts

docs/testing/test-fast-path.md
```

## Verification

```text
select services/security/authorization.py
  -> test_authorization_policy, test_csrf, test_human_action
select/run small module filter
  -> 10 tests, pass
```
