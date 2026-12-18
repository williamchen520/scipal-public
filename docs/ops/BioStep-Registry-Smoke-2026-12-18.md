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

## Boundary

```text
This validates persistent BioRun/BioStep registry writes and completion
finalization with a fake runner and with a real Scanpy PBMC3K run.
The real run forced gate_policy to none; it does not exercise human-gate
approval or production scheduler workers, and uses a minimal schema rather
than the full production migration set.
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
