# Refactor: P1-2 — executable capability falsification cases

[OVERWRITE_ALLOW]

## Why

All 18 capability manifest entries had `falsify: []`, so the registry claimed
capabilities without naming a test that could disprove their invariants.
The registry also had no Bio capability entry.

## Implementation

```text
docs/capabilities/manifest.yaml
  populated falsify entries for all 18 existing capabilities
  added cap.bio.stepwise_run for worker contract/evidence invariants
  added test references for previously untested capability entries

scripts/capability_guard.py
  validates falsify schema: test, case, expectation
  verifies test file and named test case resolve
  warns when falsify is empty

tests/test_capability_falsify.py
  reanchor ambiguity, renditions payload, kb bundle gate, release gate
  manifest falsify resolution check
```

## Verification

```text
scripts/capability_guard.py: capabilities=19 errors=0
targeted tests: 58 tests, OK (skipped=2)
```
