# Refactor: P0-1 — aggregate completed step evidence

[OVERWRITE_ALLOW]

## Why

`bio_evidence.build_computed_from_run()` requires the run's `metrics_json`
and `artifact_refs`, but stepwise completion only wrote status and an event.
The computed evidence chain therefore failed with `metric_not_found` or
`artifact_required`.

## Implementation

```text
services/runtime/bio_steps.py
  _merge_step_results():
    merge completed-step metrics_json in step order
    collect output/result artifact_refs from run checkpoints
    dedupe by artifact_id (or full item when no id)
  _finalize_run_if_complete():
    write aggregated metrics_json/artifact_refs into experiment_runs
    before emitting the steps:completed event
tests/test_bio_step_finalization.py
  aggregation and finalization tests
```

## Verification

```text
tests.test_bio_step_finalization + tests.test_bio_evidence:
  11 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
