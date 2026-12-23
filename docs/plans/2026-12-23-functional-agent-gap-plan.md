# Functional Agent Gap Plan

> Date: 2026-12-23  
> Scope: single-user Literature Agent and Bio Agent  
> Principle: one visible workflow per agent; no new subsystem without a user path  
> Status: active

## Context

The platform layer is stable, but the two functional agents still have a gap
between "capability exists" and "single-user workflow is trustworthy and
repeatable".

```text
Literature Agent:
  retrieval / evidence / QA / review pieces exist
  biggest gap: current-corpus evaluation and one repeatable topic-to-review flow

Bio Agent:
  context / code authoring / sandbox / human gate / audit pieces exist
  biggest gap: one formal BioCase-to-evidence loop, not a standalone hero script
```

## Plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| L1 | Current-corpus literature evaluation | audit report + candidate review worksheet | 50 human-reviewed current-corpus queries, at least 20 multi-hop / entity-bridge / no-answer | P0 | IN PROGRESS: audit + worksheet done; human review pending |
| L2 | Literature end-to-end workflow | one topic -> search -> evidence -> claim -> review/artifact flow | user can run one topic end-to-end without manual stitching | P0 | DONE (deterministic single-command E2E; review draft is not LLM-written) |
| B1 | Hero Case formal Bio flow | hero case through CodeWorkspace -> CodeDerivation -> signed test -> ToolRelease | same result is persisted and auditable, not only a demo script | P0 | DONE (local DB demo; production attestation-secret deployment still pending) |
| B2 | Unified BioAgent loop | one BioCase -> tool/code -> run -> inspect -> evidence flow | one run can be followed from goal to human review | P1 | DONE (local demo: run completed, metrics/artifacts hydrated, draft claim evidence attached; human decision pending) |
| E1 | Provider evaluation expansion | more golden tasks + safety/cost telemetry | at least 10-20 tasks; unsupported tools and cost reported | P1 | IN PROGRESS: 10 golden tasks; local rerun blocked by unavailable Ollama endpoint; safety/cost telemetry pending |
| U1 | Single-user run/review UX | recovery and gate visibility | user can see current gate, failed reason, checkpoint and next action | P1 | PENDING |

## Non-goals for this iteration

```text
multi-user tenancy
enterprise role matrix
SAG2 production default
new retrieval architecture
new provider runtime
```

## L1 first slice

```text
Audit current gold files:
  eval/gold/rebuild_20.jsonl
  eval/gold/sag2_literature_compatible.jsonl
  eval/gold/sag2_literature_pool.jsonl
  eval/gold/sag2_literature_reviewed.jsonl

Report:
  review status
  query class / multi-hop count
  current-corpus compatibility
  target gap
```

The audit does not create human labels. The next slice is a review worksheet
and explicit human review.

### L1.1 audit result

```text
eval/results/literature_gold_audit_2026-12-23.json

current-compatible rows: 80
human-reviewed current:  14
multi-hop current:        1
auto_candidate:          66

target gaps:
  human-reviewed: +36
  multi-hop:      +19
```

This confirms that L1 is a data/review task, not a new retrieval algorithm
task.

### L1.2 review worksheet

```text
eval/gold/current_corpus_review_worksheet.jsonl
eval/results/literature_review_worksheet_2026-12-23.json

rows:                 80
needs_review:         66
needs_confirmation:   14
multi_hop:             1
human_reviewed:        0
```

The review fields are intentionally blank. This is a review queue, not a
claim that the rows are human-reviewed.

### B1 formal Hero Case workflow

```text
scripts/run_code_workbench_hero_workflow.py

workspace:       codews_299b237ff9794de9
bad derivation:  deriv_4ae97ce117d9488e, failed, candidate
good derivation: deriv_02ba77dcf0c84836, passed, approved
tool release:    hero.code_workbench@1.0.0, approved
```

The run wrote the formal CodeWorkspace, derivations, signed test
attestations, approvals and tool release rows to the local PostgreSQL
database. Audit events include workspace creation, candidate creation, test
attestation and tool release approval.

This used a local demo attestation secret via
`SCIPAL_SANDBOX_ATTESTATION_SECRET`. A production deployment must configure
the real secret; the secret is not stored in the repository.

### L2.1 literature retrieval/evidence slice

```text
scripts/run_literature_topic_flow.py
eval/results/literature_topic_flow_2026-12-23.json

topic:
  What are the main global challenges in colorectal cancer burden despite screening?
top_k: 5
evidence_count: 5
stage: retrieval
```

The script used the current corpus through the pgvector hybrid path and
preserved paper/paragraph provenance. The claim, review and artifact stages
remain pending; this slice does not claim an end-to-end literature workflow
yet.

### L2.2 literature claim/evidence slice

```text
scripts/run_literature_claim_stage.py
eval/results/literature_claim_stage_2026-12-23.json

claim_id:      claim_2467a400548f
paper evidence: 5
```

The claim is a working draft. Each retrieved paragraph was mapped to a corpus
sentence and attached to the claim with `add_evidence`. The sentence lookup
now falls back from the corpus database to the core database.

The review and artifact stages are still pending.

### L2.3 review-draft artifact

```text
scripts/run_literature_review_stage.py
eval/results/literature_review_stage_2026-12-23.json
eval/results/literature_review_draft_2026-12-23.md

artifact_id: art_2a972c3245594918
artifact_state: draft
artifact_scope: working
source_claim: claim_2467a400548f
```

The artifact is a deterministic review draft, not an LLM-written final
review and not an approved claim. The next L2 slice should provide a
single-command orchestrator for all four stages.

### L2.4 single-command end-to-end

```text
scripts/run_literature_end_to_end.py
eval/results/literature_end_to_end_2026-12-23.json

topic: CRC burden
retrieval evidence: 5
claim: claim_2467a400548f
review artifact: art_31f7be98871142c6
artifact_state: draft
```

One command now runs:

```text
HybridSearch retrieval
  -> claim + evidence
  -> review draft markdown
  -> publication artifact
```

The review is deterministic and remains a draft; it is not an LLM-generated
final review and cannot be treated as an approved claim.

### B2.1 BioCase -> approved task graph -> queued BioRun

```text
scripts/run_bio_case_loop.py
eval/results/bio_case_loop_2026-12-23.json

case:        case_79d39ada4b1e4d3b
task graph:  tg_9e9df4a8e18f4c26, approved
run:         bio_95ec6a9885ed4537, queued
tool:        scanpy-pbmc3k@0.1.1
```

The run is queued and linked to an approved task graph. Execution, inspection
and computed-evidence attachment are still pending under B2.

### B2.2 queued run inspection

```text
scripts/inspect_bio_case_run.py
eval/results/bio_run_inspection_2026-12-23.json

run:        bio_95ec6a9885ed4537
status:     queued
metrics:    none
artifacts:  0
events:     none
```

The run can now be inspected by case, task graph, tool version, planned
digests and current status. It still has no execution output or computed
evidence.

### B2.3 executable stepwise run preparation

```text
script: --execution-mode stepwise --data-path /app/data/pbmc3k_raw.h5ad
case:   case_8cc918f20000498a
graph:  tg_1260ff698c4f4061, approved
run:    bio_7bbffa99d6f041e9, queued
```

`create_bio_run` now carries `data_path` into `planned_json`; the queued run is
stepwise and addressable by the Scanpy worker. Execution still requires a
Scanpy environment and the human approval loop.

### B2.3 execution result

```text
scripts/run_bio_case_execution.py
eval/results/bio_case_execution_2026-12-23.json

run:            bio_7bbffa99d6f041e9
status:         completed
steps:          9
checkpoints:    9
approved gates: qc, cluster, markers
```

The run was executed with the real Scanpy PBMC3K workflow inside a
throwaway container with `scanpy==1.12.6` and `leidenalg`. The three review
gates were approved through the BioStepRegistry human loop.

The `experiment_runs` row is completed, but its run-level metrics and artifact
refs still need to be hydrated from the checkpoints before computed evidence
can be attached.

### B2.4 hydrated metrics/artifacts and computed evidence

```text
scripts/hydrate_bio_run_evidence.py
eval/results/bio_case_evidence_2026-12-23.json

run:        bio_7bbffa99d6f041e9
claim:      claim_5f6ee3efd915
metric:     n_clusters = 9
artifact:   step_markers_36f3df1766
evidence:   1 computed evidence item
```

The run-level metrics and artifact reference were hydrated from the completed
checkpoints. A draft claim now has computed evidence pointing to the final
PBMC3K checkpoint artifact. Human review/decision on that draft claim remains
pending.

### E1.1 provider task expansion

```text
eval/code_rag_tasks.jsonl
  before: 3 tasks
  after:  10 unique tasks
```

The added tasks cover docstrings, type hints, new functions, negative and
division edge cases. The provider benchmark has not yet been rerun on this
larger set; safety and cost reporting remains the next E1 slice.

### E1.2 local provider rerun attempt

```text
eval/results/ts_agent_providers_10_local.json

tasks: 10
provider: local_model
result: 0 proposals
error: LLM 404 at http://localhost:11434/api/chat
```

The expanded benchmark could not run because the configured local Ollama
endpoint was unavailable. This is an environment blocker, not a provider
quality result. DSH/TS Agent re-run and cost/safety telemetry remain pending.
