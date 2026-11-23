# Subsystem Completion Plan

> Status: active plan, started after boundary-map merge.
> Goal: complete the research subsystems before the DSH-SciPal scheduler.
> Rule: scheduler work is last; it is blocked until S1–S8 pass their gates.

## 1. Current baseline

```text
codegraph P1/P2/P3            DONE
SUBSYSTEM-BOUNDARIES          DONE
boundary-map checks           DONE (#1159)
DSH-SciPal scheduler          NOT STARTED
```

Start condition:

```text
#1159 merged
boundary-map: 0 errors, 1 explicit warning
```

## 2. Classification

```text
ALREADY INTERNALIZED
  Access & Audit Log (partially strong)

PARTIAL — EXTEND
  Metadata Normalizer
  Span Anchor
  Arbitration Ticket
  Dataset Versioning
  Evidence Aggregator

NOT INTERNALIZED — DEFER
  Hypothesis Manager
  Ontology Aligner
```

## 3. Work plan

| ID | Subsystem | Priority | Status | Depends on |
|---|---|---|---|---|
| S1 | Metadata Normalizer | P0 | DONE (minimal) | S0 |
| S2 | Span Anchor | P0 | DONE (stale excluded from aggregation) | S1 |
| S3 | Arbitration Ticket | P1 | DONE (minimal) | S2 |
| S4 | Evidence Aggregator | P1 | DONE (minimal) | S3 |
| S5 | Dataset Versioning | P2 | DONE (snapshot binding) | S1, S3 |
| S6 | Access & Audit expansion | P2 | DONE (read-only ledger) | S3 |
| S7 | Hypothesis Manager | P3 | IN PROGRESS (S7-A) | S3, S4 |
| S8 | Ontology Aligner | P3 | DEFERRED (2026-11-23) | S2 |
| S9 | DSH-SciPal scheduler | IN PROGRESS | Phase 5 | S1–S8 gates |

See `S7-S8-activation-decision.md` for the activation criteria.

## 4. Task detail

### S1 — Metadata Normalizer

Status: DONE (minimal). Implemented as `services/metadata/normalizer.py`; severe errors are routed to `needs_review` via `QualityRejected`; warnings are stored in `paper_sources.metadata`. A dedicated conflict table is deferred.

Owner: ingestion / metadata.

Build:

```text
normalize authors
normalize journal full/short name
canonical DOI
year / volume / issue / pages
source-specific precedence
conflict queue
```

Acceptance:

```text
same paper from two sources -> one normalized record
DOI variants -> same canonical DOI
author order preserved; no name invention
abstract/body text not modified
ambiguous metadata -> needs_review queue
```

Non-goals:

```text
do not rewrite abstract or evidence text
do not auto-merge conflicting authors
```

### S2 — Span Anchor

Status: DONE (minimal). Anchor resolver, claim-detail enrichment and audit exist. 17/17 missing evidence rows were marked stale; the evidence aggregator now excludes claims whose latest anchor event is `anchor_stale` (currently 10 claims, 0 usable). Re-anchored 11/18 evidence rows by exact quote; 7 remain unresolved without inventing spans. Usable claims rose from 0 to 8.

Owner: evidence / paper parsing.

Build:

```text
claim -> sentence_id
sentence -> page / bbox / char_start / char_end
one-click source jump
OCR/segment anomaly queue
```

Acceptance:

```text
every accepted claim has a resolvable span
page/bbox or char offset matches source
broken span -> needs_review, not silent claim
```

### S3 — Arbitration Ticket

Status: DONE (minimal). Uses append-only `claim_card_events` with `ticket:*` actions; no new table and no direct claim write. Evidence aggregation now honors the latest ticket state: `rejected_rerun` and `disputed` claims are excluded.

Owner: review / evidence.

Build on existing `adjudications` / `rag_adjudications`; do not create a separate
claim ledger.

States:

```text
pending -> reviewing -> accepted_main | accepted_side | rejected_rerun | disputed
```

Acceptance:

```text
ticket records actor, time, decision, reason
ticket does not write final claim directly
evidence module applies the final decision
```

### S4 — Evidence Aggregator

Status: DONE (extended). Read-only counts, mean strength, journal distribution, and a per-hypothesis view over linked claims; `evidence_level` remains explicitly `not_available`.

Owner: evidence read model.

Build:

```text
support / oppose / neutral counts
journal and evidence-level distribution
per-hypothesis view
read-only report
```

Acceptance:

```text
aggregation is reproducible from claim_evidence
no automatic truth score
no automatic hypothesis acceptance
```

### S5 — Dataset Versioning

Status: DONE (minimal). `claim_card_evidence.corpus_snapshot_id` added; new evidence accepts an explicit snapshot; existing evidence without a snapshot is reported as unknown, not backfilled.

Owner: ingestion / reproducibility.

Reuse:

```text
rag_runs.snapshot
experiment_revisions.hash
ingest_tracking_batches
```

Add:

```text
corpus version label
evidence -> corpus version binding
incremental update log
```

Acceptance:

```text
any claim can name the corpus snapshot it came from
old snapshot can be selected for reproduction
```

### S6 — Access & Audit expansion

Status: DONE (read-only ledger). Aggregates claim events, adjudications, review events, import sessions, audit events; roles are attached from memberships. Role enforcement is deferred.

Owner: security / audit.

Reuse existing append-only:

```text
audit_event
audit_ledger
tenancy_audit
```

Add:

```text
who created hypothesis
who adjudicated
who bulk-imported
who changed boundary config
roles: researcher / admin / viewer
```

Acceptance:

```text
human actions are append-only
no delete/update path
business DB not used as audit sink
```

### S7 — Hypothesis Manager

Status: S7-A/B/C/D/E DONE; S7-F hypothesis API + scipal-hypothesis MCP added (DSH panel). Candidate extraction applies relevance/per-paper filters and a conservative relation proposal (`supports`/`opposes` only on explicit markers; otherwise neutral). Unicode hyphens are normalized; proposed candidates can update relation on re-collection.

Only after research mode activation.

Data model:

```text
hypotheses
hypothesis_versions
hypothesis_evidence
hypothesis_status
```

Rules:

```text
human creates hypothesis
system attaches evidence
system never auto-accepts hypothesis
DSH side-check is displayed separately
```

### S8 — Ontology Aligner (DEFERRED)

Do not build an ontology database.

Use external:

```text
GO
MeSH
NCBI Gene
```

Rules:

```text
return candidate mappings
ambiguous mapping -> human confirmation
never force-merge entities
```

### S9 — DSH-SciPal scheduler

Status: Phase 1–5 B-lite implemented; `hypothesis_collect` joins the durable worker loop. See [S9-hypothesis-collect.md](S9-hypothesis-collect.md) and [S9-hypothesis-watch.md](S9-hypothesis-watch.md).

Expected architecture:

```text
DSH = orchestrator
SciPal = domain + evidence
PostgreSQL task table = durable state
worker = execution
```

## 5. Execution order

```text
Phase A  S1 Metadata -> S2 Span
Phase B  S3 Arbitration -> S4 Aggregator
Phase C  S5 Dataset versioning -> S6 Audit
Phase D  review S7/S8 activation
Phase E  S9 scheduler
```

Each phase:

```text
implement
test
boundary check
human review
merge
```

## 6. Non-goals

```text
do not build a scheduler before S1–S8 gates
do not create a second claim ledger
do not build an ontology database
do not auto-accept hypotheses
do not auto-merge entities
do not let tooling write runtime DB
```

## 7. Review gates

| Gate | Condition |
|---|---|
| G1 | S1 + S2 accepted; evidence spans resolve |
| G2 | S3 + S4 accepted; tickets do not write claims directly |
| G3 | S5 + S6 accepted; snapshot and audit reconstructable |
| G4 | S7/S8 activation decision |
| G5 | scheduler design approved |

## 8. Current next step

```text
S1 Metadata Normalizer
```

Before coding S1:

```text
1. inspect papers schema and ingestion parsers
2. define normalized metadata contract
3. define conflict queue behavior
4. write tests for DOI/author/journal normalization
```
