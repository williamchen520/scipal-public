# Bio DSH Adapter Contract

> Version: 1.0  
> Date: 2026-12-15  
> Status: proposed B0 contract; no runtime implementation yet  
> Related: `docs/contracts/bio-case-taskgraph-code-contract.md`, `docs/contracts/bio-execution-site-contract.md`, `docs/adr/ADR-007-bio-execution-topology.md`

## 1. Role

`DSHAdapter` is the thin integration between DSH (planning/coding/explanation) and SciPal (authority/control/evidence).

It is not:

```text
a production runner
a site access layer
a holder of production data DSN
a source of truth for case/run/evidence state
a shell escape hatch
```

## 2. Authority boundary

```text
DSH may propose BioPlan / TaskGraph / parameters
DSH may create/edit CodeWorkspace and submit derivations
DSH may call SciPal APIs and render results
DSH may not independently approve its own plan, promote its own ToolRelease, write claim evidence, or bypass human gates
SciPal stores authoritative state
SiteRunner executes approved bundles
Human approves high-impact transitions
```

## 3. Tool surface (minimum)

Names are illustrative but the semantics are contractual:

```text
bio_case_create
bio_case_get
bio_taskgraph_propose
bio_taskgraph_get
bio_taskgraph_validate
bio_run_submit
bio_run_status
bio_execution_observation_get
bio_evidence_get
bio_report_create
bio_review_submit
```

Every tool returns a structured envelope:

```json
{
  "ok": true,
  "data": {},
  "meta": {
    "schema_version": 1,
    "source": "scipal",
    "trace_id": "trace_...",
    "plan_hash": "sha256:..."
  },
  "error": null
}
```

Rules:

```text
errors have stable codes and no raw stack traces
agent must not receive raw dataset bytes
plan-hash is echoed in run operations
adapter never reads SciPal DB directly
adapter never calls SiteRunner directly
adapter never exposes an arbitrary shell tool in production
```

## 4. PlanHash

The adapter submits TaskGraph to SciPal and receives the canonical `plan_hash`. It cannot set the hash itself.

```text
1. propose graph
2. SciPal validates and computes hash
3. human approves the frozen graph
4. run references that hash
5. any change creates a new graph version/hash
```

## 5. RunVersion

```text
run_version starts at 1
rerun creates a new run_id + parent_run_id + incremented run_version
history is immutable
run submit uses idempotency key + plan_hash
```

## 6. ExecutionObservation

ExecutionObservation is produced by SiteRunner/SciPal, not by DSH.

```json
{
  "observation_id": "obs_...",
  "run_id": "run_...",
  "site_id": "site_...",
  "engine": "nextflow|slurm|tes|local|instrument",
  "schema_version": 1,
  "sequence": 12,
  "state": "running",
  "counts": {"total": 8, "done": 5, "failed": 0},
  "progress": {"completed": 5, "total": 8, "unit": "task"},
  "stages": [],
  "task_attempts": [],
  "observed_at": "2026-12-15T12:00:00Z"
}
```

Rules:

```text
observations are append-only and ordered by sequence
same (run_id, sequence) is idempotent
DSH may render observations but cannot fabricate them
```

## 7. ReviewRecord

```json
{
  "review_id": "review_...",
  "subject_type": "case|taskgraph|run|artifact|report",
  "subject_id": "...",
  "reviewer_type": "human|model",
  "verdict": "supported|refuted|needs_work|inconclusive",
  "evidence_refs": [],
  "risks": [],
  "next_action": "",
  "created_at": "2026-12-15T12:00:00Z"
}
```

Rules:

```text
model review is evidence, not authority
human review may block or release a gate
a ReviewRecord never changes a claim directly
```

## 8. Forbidden channels

```text
direct SSH to sites/instruments
raw production DSNs in DSH
dcs_cli-like arbitrary command escape hatch
local .dsh files as authoritative state
production image modification in place
self-approval of TaskGraph or ToolRelease
writing claim/evidence tables from DSH
```

## 9. Failure and resume

```text
DSH disconnect does not stop SciPal runs
SciPal worker/site runner owns lease, retry and resume
DSH reconnect reads authoritative case/run/observation state
```

## 10. Acceptance

```text
1. adapter has no site DSN / SSH credential
2. adapter cannot approve its own plan
3. adapter uses plan_hash for all run operations
4. execution observation comes from SiteRunner
5. review cannot bypass human gate
6. no escape hatch in production mode
```
