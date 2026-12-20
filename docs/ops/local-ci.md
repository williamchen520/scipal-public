# Local CI

`scripts/local_ci.py` is the local, offline entry point for the core
repository gates. It complements the GitHub PR workflow when Actions was
unavailable.

## Run

```powershell
python scripts/local_ci.py
```

With the dedicated PostgreSQL test env:

```powershell
python scripts/local_ci.py `
  --env-file deploy/.env.test `
  --require-test-db
```

Fast checks only:

```powershell
python scripts/local_ci.py --skip-tests
```

## Checks

```text
migration lock status
Flask routes vs ARCHITECTURE.json
generated artifact parity
code graph parity
import boundaries
spec compile
code budget
full unittest suite
```

The unittest step delegates to `scripts/run_tests.py` and writes:

```text
artifacts/local-ci-tests.json
artifacts/local-ci-results.json
```

## Boundaries

This is a local fallback, not a replacement for remote branch protection.
GitHub Actions remains the authoritative PR check once Actions billing is
restored. The local script does not start PostgreSQL; use
`deploy/.env.test` with an existing test database for PostgreSQL-backed
tests.

## PostgreSQL E2E

Run `python scripts/local_pg_e2e.py` for the core code/memory PostgreSQL E2E tests.

## Frontend E2E

```powershell
cd frontend/e2e
npm ci
npx playwright install chromium
npx playwright test
```

The test run also writes `tests_run` / `tests_skipped`; `scripts/check_scale_counters.py` uses them to verify README/architecture counters.

The fast checks also validate `GOVERNANCE-EXCEPTIONS.md` structure, required fields and PR ordering.
