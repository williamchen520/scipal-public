# Affected-Test Fast Path — T7

## Purpose

The fast path shortens local PR iteration while keeping the full default suite
as the merge gate.

```text
PR / local iteration:
  affected tests

before merge:
  full default suite via local_merge_gate
```

## Commands

```bash
python scripts/select_tests.py --base github/dev
python scripts/select_tests.py --base github/dev --run
python scripts/select_tests.py --base github/dev --json
```

The selector scans test imports and changed test files. Selection is
conservative:

```text
changed test file        -> run that test module
changed Python module    -> run tests importing that module
docs only                -> run nothing
unmapped changed path    -> fall back to the full default suite
```

`--run` uses the normal runner. Its `--modules` filter keeps the same
results/duration model:

```bash
python scripts/run_tests.py --suite unit \
  --modules test_authorization_policy,test_human_action
```

## Merge rule

The fast path is never the merge gate. Before merge:

```bash
python scripts/local_merge_gate.py
```

That runs the full default suite plus the static and observability checks.

## CI adoption

`.github/workflows/pr.yml` now uses the same `run_tests.py` runner with
`--lock`, writes `artifacts/test-run.log`, and runs
`scripts/test_observability.py` for history/slow/flaky artifacts.
