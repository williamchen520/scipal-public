# Refactor: E13 Offline Deployment, Upgrade and Rollback

[OVERWRITE_ALLOW]

## Why

The offline bundle builder produced file hashes and an install script, but
there was no reusable bundle verifier, air-gap report, upgrade/rollback plan or
environment fingerprint contract.

## Implementation

```text
scripts/offline_release.py
  verify_bundle
  air_gap_report
  plan_upgrade
  plan_rollback
  environment_fingerprint

tests/test_bootstrap_personal.py
  bundle tamper detection
  network install command reporting
  upgrade/rollback backup requirement
  env fingerprint without exposing values
```

## Compatibility

```text
existing deploy/build_offline_bundle.py remains unchanged
existing Docker Compose deployment remains the supported path
Helm/K8s is optional and not required
```
