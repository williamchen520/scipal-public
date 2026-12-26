# Refactor: T6 test observability

[OVERWRITE_ALLOW]

## Why

The runner produced duration/results without commit metadata, per-test timing,
or persistent history. Failures were printed but not retained in a dedicated
log, and flaky reporting was a separate optional step.

## Implementation

```text
scripts/test_runner_worker.py
  per-test duration capture

scripts/run_tests.py
  commit/tree metadata
  failure/error counts
  per-test duration in results
  worker stdout/stderr log
  environment/resource fields

scripts/test_observability.py
  commit-bound history entry
  slow-test report
  flaky-candidate report
  no retry

scripts/local_ci.py
  writes history/slow/flaky reports after the full test run
```

## Verification

```text
run_tests small pattern -> commit-bound results with durations
test_observability -> history + slow report + flaky report
flaky candidates remain advisory
```
