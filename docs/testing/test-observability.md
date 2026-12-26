# Test Observability — T6

## Runner outputs

Every `run_tests.py` run now writes:

```text
duration JSON
  commit / tree
  generated_at
  suite / workers / workers_detail
  tests_run / tests_skipped / failures / errors
  environment
  log_file

results JSON
  commit / tree / suite / workers / duration_seconds
  tests with status and duration_seconds

log
  artifacts/test-run.log (worker stdout/stderr)
```

The default local full gate calls `scripts/test_observability.py` after the
unit tests and writes:

```text
reports/test-history.jsonl
reports/slow-tests.json
reports/flaky-tests.json
```

These generated reports are ignored by git.

## Manual use

```bash
python scripts/test_observability.py \
  --results artifacts/test-results.json \
  --duration artifacts/test-duration.json \
  --write-history \
  --top 50
```

## History and flaky handling

Each history entry records commit/tree, suite, worker count, failures,
durations, resource details, and per-test status/duration.

The flaky report is advisory and is never a reason to silently retry a test.
There is no automatic retry path in the runner; candidates are reported from
history so a human can investigate.

`--strict` can make a standalone observability run exit nonzero when candidates
exist, but it still does not modify test results.
