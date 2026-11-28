# ADR-004: Audit-first retrieval over aggregate recall alone

- Date: 2026-11-18
- Status: accepted
- Related: `ARCHITECTURE.md`, `docs/architecture/Audit-First-Retrieval.md`

## Context

A retriever can place a gold sentence in the top-k and still leave the user
unable to audit the answer: the sentence may be uncited, detached from the
claim it supports, or missing a facet the question requires. Aggregate recall
does not expose those failures.

## Decision

Treat auditability as a first-class requirement:

```text
rank sentence-level evidence
record provenance and retrieval/rerank scores
record whether each sentence was cited
map claims to evidence
expose unknown / uncited / partial coverage
require human review for claim and evidence decisions
```

The system may report negative results and residual error surfaces. It must
not present aggregate recall as proof that an answer is auditable.

## Why

- Scientific answers need traceable evidence, not only a ranked list.
- An audit ledger makes failures reproducible and reviewable.
- The human is a runtime node, not a passive recipient of an answer.
- Negative results are more useful than a polished but unverifiable metric.

## Consequences

- Additional schema and write paths for evidence and audit events.
- More explicit review states and UI surface.
- Evaluation must separate retrieval recall from audit coverage.
- The system must state what it does **not** verify: biological conclusions,
  source correctness, and full claim entailment.

## Rejected alternative

```text
Optimize only recall@k / nDCG@k
  rejected: hides uncited evidence, missing facets, and unsupported claims
```
