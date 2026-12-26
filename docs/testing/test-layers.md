# Test Layers

## Commands

```bash
python scripts/run_tests.py --layer unit
python scripts/run_tests.py --layer integration
python scripts/run_tests.py --layer smoke_fast
python scripts/run_tests.py --layer coldstart_smoke
python scripts/run_tests.py --layer unit,integration,smoke_fast
```

## Layer manifest

`tests/test_layers.json` maps every `tests/test_*.py` module to one layer.
`scripts/check_test_layers.py --check` fails when a module is missing, stale,
or assigned to an unknown layer.

## Heavy modules

```text
coldstart_smoke:
  test_clean_machine_smoke
  test_code_graph_bindings
  test_cross_schema_write_guard
  test_guard_provenance
  test_no_bare_except
  test_select_limit_audit
```

## PR / release policy

```text
normal PR:       unit, integration, smoke_fast
high-risk path:  all four layers
tag/release:     all four layers
```

High-risk path categories are registered in `scripts/classify_changes.py`:

```text
migrations
bootstrap
module scanning
sandbox initialization
```

CI uses `scripts/plan_test_layers.py --github-output` to produce the layer
list. The local full merge gate remains the full default suite.

## Developer note

Do not add `@pytest.mark` yet. This repository uses unittest and the canonical
runner is `scripts/run_tests.py`; layer metadata lives in the manifest so no
test logic needs to change.
