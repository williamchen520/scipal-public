# BioStep Registry Persistence Smoke — 2026-12-18

> Status: passed
> Scope: `BioStepRegistry` + `ScanpyRunCoordinator` against a real PostgreSQL 16 instance

## Environment

```text
PostgreSQL server: postgres:16 (Docker)
application container: scipal-app:latest
schema: minimal public schema for experiment_runs, experiment_run_events,
        bio_run_steps, bio_run_checkpoints
runner: deterministic FakeRunner (no scanpy compute)
```

The smoke used a minimal schema crafted for this test, not a full production
migration set. It validates the registry SQL paths, step/checkpoint persistence,
run finalization and the run-event outbox insert.

## Execution

```text
workspace_id: ws_default
run_id:       run_registry_smoke
contract:     pbmc3k_contract() with gate_policy forced to none
steps:        9
runner:       FakeRunner
```

The coordinator ran all nine persisted steps through
`ScanpyRunCoordinator.advance()`, wrote checkpoints, then finalized the run.

## Result

```json
{
  "advance_status": "completed",
  "steps": 9,
  "checkpoints": 9,
  "runner_calls": 9,
  "run_status": "completed",
  "contract_hash_present": true,
  "events": 1,
  "step_statuses": [
    "completed", "completed", "completed", "completed", "completed",
    "completed", "completed", "completed", "completed"
  ]
}
```

## Real Scanpy + PBMC3K through the registry

```text
scanpy 1.12.6 + leidenalg
PBMC3K raw shape: 2700 cells x 32738 genes
runner: ScanpyLocalRunner (real scripts/scanpy_pbmc3k_step.py)
contract: pbmc3k_contract with gate_policy=none
run_id: run_registry_real_scanpy
advance_status: completed
steps: 9
checkpoints: 9
run_status: completed
contract_hash_present: true
events: 1
last_checkpoint: ckpt_1d32b259d9da4557
elapsed: 328.97 s
```

## Real Scanpy + human-gate approvals

```text
contract: pbmc3k_contract with real review_after gates
run_id: run_registry_gates
approvals:
  step_qc_0c39f0c1f1
  step_cluster_fbfee3a34e
  step_markers_9e4fcaae48
reviews written: 3
steps: 9
checkpoints: 9
run_status: completed
events: 1
elapsed: 341.56 s
```

The coordinator stopped at each `review_after` gate, `approve_step()` wrote a
human review and marked the gate approved, then `advance()` resumed and
finished the workflow.

## approve_before gate

```text
contract: pbmc3k_contract, qc gate_policy=approve_before, other gates none
run_id: run_approve_before
first advance: awaiting_approval
waiting_for: step_qc_02c1ef93c8
runner calls before approval: 1 (load step only; qc not executed)
after approve_step: gate_status=approved
second advance: completed
steps: 9
checkpoints: 9
reviews: 1
qc gate: approve_before / approved
```

## Durable Scanpy worker + gate loop

```text
worker: services/runtime/scanpy_worker.py
run_id: run_worker_scanpy
contract: pbmc3k_contract with real review_after gates
input: PBMC3K 2700 x 32738
worker results:
  1. waiting_human  step_qc_9fd761125d
  2. waiting_human  step_cluster_f44580f1d4
  3. waiting_human  step_markers_139c1479f9
  4. null (no queued run after approval loop completed)
run_status: completed
steps: 9
checkpoints: 9
reviews: 3
events: 2 (step completion + worker completion)
elapsed: 341.63 s
```

## Boundary

```text
This validates persistent BioRun/BioStep registry writes and completion
finalization with a fake runner, a real Scanpy PBMC3K run, and the persisted
review_after and approve_before human-gate paths.
It still uses a minimal schema rather than the full production migration set,
and the worker smoke uses a local manual approval loop rather than a deployed
daemon/scheduler.
```

## Reproduce (outline)

```text
1. start a PostgreSQL 16 container
2. create minimal experiment_runs / experiment_run_events /
   bio_run_steps / bio_run_checkpoints tables
3. insert one experiment_runs row
4. in the app container with SCIPAL_CORE_DSN configured:
   run ScanpyRunCoordinator.advance with pbmc3k_contract gates disabled
   and a fake runner
5. assert 9 steps / 9 checkpoints / run completed / one event
6. remove containers and temporary files
```
