# Refactor: P1-1 — resolve Scanpy workflow contract from the run

[OVERWRITE_ALLOW]

## Why

The durable Scanpy worker always passed `pbmc3k_contract()` to the
coordinator. A second workflow could not run without changing worker code.

## Implementation

```text
services/runtime/bio_workflow.py
  resolve_planned_workflow_contract(planned, expected_hash):
    read planned_json.workflow_contract
    accept a full workflow-shaped tool_contract as fallback
    validate the contract and verify workflow_contract_hash when present
    fail with workflow_contract_required / workflow_contract_hash_mismatch

services/runtime/scanpy_worker.py
  resolve the contract from the claimed run row
  pass the resolved contract to ScanpyRunCoordinator
  contract failures mark the run failed through the normal worker path

services/experiments/bio_runs.py
  accept payload.workflow_contract on run creation
  validate it, compute its hash, persist both in planned_json and the run row

scripts/run_bio_case_execution.py
  resolve the contract from the run instead of importing pbmc3k_contract
```

## Verification

```text
tests.test_scanpy_worker: 6 tests, OK
tests.test_bio_run_workflow_contract: 1 test, OK
```
