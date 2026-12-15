# ADR-005: Bio run contract and `bio_runner` port

- Date: 2026-12-14
- Status: proposed
- Related: `docs/adr/ADR-007-bio-execution-topology.md`, `docs/architecture/Bio-Agent-Integration-Proposal-v0.1.md`,
  `docs/architecture/HITL-Architecture-v1.md`,
  `docs/architecture/Data-Ownership-Contract.md`
- Scope: contract only; no runtime implementation in this ADR

## Context

SciPal has several useful execution-related objects, but they are not one
production run model:

```text
experiments       experiment definition + content revision
experiment_runs   manual protocol run; text planned/actual fields
agent_tasks       scheduling/admission task; task types are a hard-coded whitelist
harness.runs      evaluation run
```

`agent_tasks` is not a bio run. Its route whitelists five task types
(`routes/agent_tasks.py:16`) and the worker implements three execution branches
(`services/scheduler/worker.py:200`). Review/QA long tasks use an in-process
thread pool (`services/runtime/async_tasks.py:21`). That is acceptable for a
research preview, not for a Nextflow/SLURM/TES job that may run for hours and
must survive a Flask restart.

The existing `experiment_runs` table contains `planned_json`, `actual_json`,
`observations`, `result`, `started_at` and `ended_at`
(`deploy/sql/scipal_core_schema.sql:350`), but it has no runner job id, code
version, parameter version, artifact references, metrics, or correlation id.
Adding a second `bio_runs` table would create a fifth run model.

## Decision

### 1. Keep four concepts separate

```text
experiments       domain definition / revision
experiment_runs   production execution instance of an experiment
agent_tasks       admission and scheduling envelope
harness.runs      evaluation-only trial run
```

`experiment_runs` is the production run source of truth. `agent_tasks` is not a
run; it may schedule work that creates or advances a run. `harness.runs` remains
isolated for evaluation.

No new `bio_runs` table is introduced.

### 2. Extend `experiment_runs` additively

Required production fields:

```text
run_id                  stable run identifier
experiment_id           definition the run belongs to
workspace_id            tenant/workspace boundary
parent_run_id           optional rerun/parameter branch parent
status                  queued | running | paused | waiting_human |
                        completed | failed | cancelled
phase                   parameter | execution | result
runner_kind             nextflow | tes | slurm | local
runner_job_id           external runner identifier
code_version            tool@version or manifest version
image_digest            immutable container/image digest
parameter_version       parameter-set version/hash
planned_json            JSONB; typed parameter plan
actual_json             JSONB; observed result
metrics_json            JSONB; QC/metrics
artifact_refs           JSONB; artifact_id + sha256 + role
error_code              stable failure code
error_message           redacted message
correlation_id          cross-system trace id
started_at / finished_at timestamptz
```

`planned_json` and `actual_json` should become JSONB; existing text rows must be
backfilled with an explicit cast. The migration is additive and must not
rewrite historical manual runs.

### 3. Define `bio_runner` as a Port

`bio_runner` is an execution-plane Port. SciPal must not launch compute in the
Flask process.

```python
class BioRunnerPort(Protocol):
    def submit(self, request: RunRequest) -> RunnerReceipt: ...
    def status(self, runner_job_id: str) -> RunnerStatus: ...
    def collect(self, runner_job_id: str) -> RunResult: ...
    def cancel(self, runner_job_id: str) -> CancelResult: ...
```

Optional capability methods (not required in v1):

```text
pause / resume / stream_events
```

### 4. RunRequest / RunnerReceipt / RunResult

```text
RunRequest
  run_id
  workspace_id
  experiment_id
  tool_id
  tool_version
  engine_ref
  image_digest
  parameter_set_id
  parameter_version
  parameters              JSON object
  input_artifact_refs     [{artifact_id, sha256, role}]
  data_class              raw | public | mixed
  idempotency_key
  correlation_id

RunnerReceipt
  runner_job_id
  accepted
  status
  external_uri?

RunnerStatus
  runner_job_id
  status                  queued | running | paused | waiting_human |
                          completed | failed | cancelled
  phase
  progress                optional numeric/text
  message                 redacted
  updated_at

RunResult
  runner_job_id
  status
  actual                  JSON object
  metrics                 JSON object
  artifact_refs           [{artifact_id, sha256, role, media_type}]
  log_refs                [artifact_id or URI]
  error_code / error_message
  started_at / finished_at
```

Rules:

```text
1. submit is idempotent by idempotency_key + workspace
2. runner_job_id is external and never invented by SciPal
3. collect is read-only and repeatable
4. cancel is best-effort; it never fabricates a terminal state
5. SciPal stores artifact references, not runner payload bytes
6. failed/cancelled runs never produce a successful artifact
7. data_class and workspace are checked before submit and before collect
8. runner errors are mapped to stable failure codes; raw stack traces stay in logs
```

### 5. Task/run handoff

```text
agent_tasks
  -> admission (what is allowed to run)
  -> creates or advances experiment_runs
  -> submits bio_runner
  -> persists runner_job_id
  -> polls/ingests runner events
  -> writes run status and artifacts
```

`agent_tasks` remains the only scheduling admission surface. `experiment_runs`
is the only production execution state. The `bio_runner` adapter is the only
component that talks to Nextflow/TES/SLURM/DSH compute.

### 6. Streaming and recovery

The first version may poll `status` and `collect`. If streaming is added:

```text
RunnerEvent
  run_id
  seq
  kind        submitted | heartbeat | log | metric | artifact | status
  payload
  created_at
```

Events must be ordered by `seq`, idempotent by `(run_id, seq)`, and stored
outside the HTTP request. Process restart must recover from persisted run
state and `runner_job_id`; it must not lose a queued run.

### 7. Failure and retry

Centralize retry in the run service / scheduler, not in bio plugins. The bio
plugin boundary already forbids custom retry/backoff
(`scripts/bio_boundary_guard.py`).

```text
retryable: runner unavailable, transient network, lease expired
non-retryable: invalid input, scope rejected, missing reference, OOM
human_required: QC failure, parameter out of bounds, result acceptance
```

Maximum attempts and backoff belong to the run policy, not the bio plugin.

## Rejected alternatives

```text
Use agent_tasks as the bio run
  rejected: scheduling state is not execution state; task types are a whitelist

Run Nextflow/SLURM inside Flask
  rejected: process lifetime, resource limits, no durable recovery

Add bio tasks only to routes/agent_tasks.py
  rejected: creates a second execution path and a second run state

Use harness.runs as production runs
  rejected: harness is an evaluation sandbox, not a production ledger

Add a new bio_runs table
  rejected: another run model; extend experiment_runs instead
```

## Consequences

- One production run model and one external runner boundary.
- Bio migration may require additive `experiment_runs` columns and JSONB
  conversion.
- The existing task whitelist must eventually become registry/capability-driven;
  this ADR does not authorize that change.
- Runner events/outbox may become necessary once polling is not enough.
- Existing manual `experiment_runs` rows must remain readable.

## Open questions

```text
1. Does experiment_runs already have a workspace-scoped foreign key policy?
2. Which runner is first: Nextflow, TES, SLURM, or DSH local?
3. Is `phase` per run or per run step? v1 proposes per run with optional steps.
4. Who owns timeout and retry: experiment runner or scheduler?
5. What is the retention policy for logs and large artifacts?
```

## Definition of done

```text
RunContract is frozen and reviewed
bio_runner Port has a fixture adapter and contract tests
experiment_runs has additive migration + backfill plan
Flask does not own a compute process
agent_tasks, experiment_runs, harness.runs are visibly distinct
```
