# Refactor: T5 explicit environment suite

[OVERWRITE_ALLOW]

## Why

The environment tests were discoverable through T2's `--suite env` flag, but
there was no dedicated, explicit entry and no single place listing the
environment inventory.

## Implementation

```text
scripts/run_env_tests.py
  --list / --suite / --env-file / --workers / --timeout / --lock
  delegates to scripts/run_tests.py

docs/testing/test-environment-suite.md
  explicit inventory, commands and safety rules
```

## Verification

```text
env list suite=env count=64
env-pg list count=59
ephemeral PostgreSQL smoke:
  env-pg + test_real_pg_channel.py passed with isolated clone cleanup
```
