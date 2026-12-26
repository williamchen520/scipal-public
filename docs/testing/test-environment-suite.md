# Explicit Environment Suite — T5

## Entry point

```bash
python scripts/run_env_tests.py --list --suite env
python scripts/run_env_tests.py --suite env --env-file deploy/.env.test
python scripts/run_env_tests.py --suite env-pg --env-file deploy/.env.test --workers 2
```

`run_env_tests.py` is the explicit environment-suite entry. It delegates to
`scripts/run_tests.py`, so T4 database isolation and T3 resource controls apply.

## Inventory

```text
env_gated decorated entries     64
hidden in default suite         62
active in default suite          2

families
  env-pg                        59
  env-runtime                    3
  e2e                            1
  env-os                         1
```

The two active entries are still env-gated; they are visible in the default
suite only because their local fixture conditions currently pass. The explicit
env suite lists all 64 env-gated entries so no decorated test is forgotten.

## Required behavior

```text
--env-file is mandatory for execution
env suites cannot run with the default unit gate
each worker gets an isolated test database clone
default suite remains 2892 tests, skipped=0
configuration errors return code 2
```

## Example

```bash
python scripts/run_env_tests.py \
  --suite env \
  --env-file deploy/.env.test \
  --workers 2 \
  --timeout 1800 \
  --lock
```

The command writes:

```text
artifacts/env-suite-duration.json
artifacts/env-suite-results.json
```

## Safety

The admin DSN must connect to a maintenance database and must have `CREATEDB`.
The T4 strict guard forbids production DSNs and requires `*test*` base database
names.
