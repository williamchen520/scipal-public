# Flaky Test Report (stage 1)

## What exists

- `scripts/run_tests.py --results artifacts/test-results.json` records every
  test's `id` and `status` (`pass` / `fail` / `skip`).
- `scripts/test_observability.py --write-history` writes commit-bound history,
  slow-test reports, and flaky-candidate reports.
- `scripts/local_ci.py` and `.github/workflows/pr.yml` call the observability
  step and upload the reports; no automatic quarantine/retry is performed.
- `scripts/flaky_report.py` flags a test when its last 3 results contain both
  `pass` and `fail`; `test_observability.py` calls the same detector.

## What does not exist yet

Automatic quarantine is not implemented. A candidate is reported, not skipped;
a human decides whether to fix, quarantine, or accept the flake.

## Why staged

Quarantine changes what blocks a merge. It needs a stable test ID scheme and a
policy for "quarantined test still runs but does not gate". Shipping detection
first gives real history before changing the gate.
