# Refactor: unittest test layering

[OVERWRITE_ALLOW]

## Why

Avoid a pytest migration while adding explicit test cost layers and conditional
execution.

## Implementation

```text
tests/test_layers.json
  718 test modules mapped to unit/integration/smoke_fast/coldstart_smoke

scripts/check_test_layers.py
  manifest generator and validator

scripts/run_tests.py / scripts/test_runner_worker.py
  --layer comma-separated filter

scripts/classify_changes.py
  high-risk coldstart path classification

scripts/plan_test_layers.py
  PR/tag/high-risk layer plan

plan_test_layers.py + pr.yml
  normal PR excludes coldstart; tag/high-risk includes it
```

## Verification

```text
TEST_LAYERS_OK modules=718 layers={'coldstart_smoke': 6, 'integration': 96,
  'smoke_fast': 9, 'unit': 607}
high-risk bootstrap/sandbox paths -> coldstart_required true
layer-filtered runner smoke -> pass
unknown layer -> configuration error
```
