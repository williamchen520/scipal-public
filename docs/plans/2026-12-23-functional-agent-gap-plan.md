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
| L2 | Literature end-to-end workflow | one topic -> search -> evidence -> claim -> review/artifact flow | user can run one topic end-to-end without manual stitching | P0 | PENDING |
| B1 | Hero Case formal Bio flow | hero case through CodeWorkspace -> CodeDerivation -> signed test -> ToolRelease | same result is persisted and auditable, not only a demo script | P0 | PENDING |
| B2 | Unified BioAgent loop | one BioCase -> tool/code -> run -> inspect -> evidence flow | one run can be followed from goal to human review | P1 | PENDING |
| E1 | Provider evaluation expansion | more golden tasks + safety/cost telemetry | at least 10-20 tasks; unsupported tools and cost reported | P1 | PENDING |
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
