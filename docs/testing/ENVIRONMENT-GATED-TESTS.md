# Environment-Gated Tests

The default local test suite must produce zero skipped tests. Tests that need a
real PostgreSQL connection, external model/runtime assets, or OS privileges are
explicitly environment-gated instead of being reported as skipped.

## Mechanism

`tests/support/env_gate.py` exposes `env_gated(condition)`. When the condition
is false, the decorated test class or method is removed from module discovery.
When the condition is true, the test runs normally.

This means:

```text
default run: no skipped entries, environment tests are not discovered
environment run: tests are enabled by the required environment variables
```

## Running gated tests

Use the normal runner with an explicit environment file:

```bash
python scripts/run_tests.py --env-file <your-test.env>
```

If PostgreSQL tests are required to pass rather than be gated, also validate
the test database configuration:

```bash
python scripts/run_tests.py --env-file <your-test.env> --require-test-db
```

Required environment families include:

```text
SCIPAL_PG_DSN / SCIPAL_CORE_DSN / SCIPAL_PG_CORPUS_DSN
SCIPAL_PROPOSAL_TEST_DB
SCIPAL_PG_OWNER_DSN
```

## Obsolete tests removed

```text
tests/test_p3_shadow_report.py
  3 tests for the removed legacy P3 report

tests/test_literature_sources.py::EuropePmcTests::test_download_and_import_writes_file
  1 test for a removed EuropePMC method
```

## Result

```text
default suite: 2783 tests, 0 skipped
environment-gated entries: 62
```
