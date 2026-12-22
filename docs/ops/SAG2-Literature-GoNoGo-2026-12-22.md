# SAG2 Literature RAG Go/No-Go — 2026-12-22

> Decision: keep the experiment, defer production integration  
> Production default: no  
> Experiment flag: `SCIPAL_SAG2_LITERATURE_MODE` (disabled unless explicitly set)

## Recommendation

Do **not** make SAG2 a production retrieval default. Keep it as an
offline/opt-in experiment until a current-corpus, human-reviewed gold set and a
larger comparison are available.

This is a "keep experiment" decision, not an "integrate" decision.

## Evidence

```text
L2 baseline on compatible mapping (76 answerable queries):
  PostgreSQL FTS: Recall@10 0.1316, MRR 0.1250, nDCG@10 0.1267
  current hybrid: Recall@10 0.5592, MRR 0.4213, nDCG@10 0.4498
  hybrid refusal_accuracy: 0.0

L3 comparison pilots:
  3-query pilot: baseline / 1-hop / 2-hop all Recall@10 0.3333
  2-query decision pilot: baseline / 1-hop / 2-hop all Recall@10 0.5
  decision model calls: 6 (1-hop), 8 (2-hop) for 2 queries
  decision model did not improve quality in that pilot

Evaluation set:
  compatible rows: 80
  answerable rows: 76
  review_status: 14 legacy_curated, 66 auto_candidate
  multi_hop: 1
  the L1.2 50-query reviewed set uses legacy corpus IDs and is not compatible
```

## Why not integrate

```text
no observed quality gain in either small comparison
no latency or token accounting
no large human-reviewed multi-hop set
the compatible set is mostly auto_candidate and has one multi-hop query
the guard is a validation function, not wired into a production path
```

The hybrid baseline is already substantially stronger than lexical-only. SAG2
has not yet shown an increment over the existing hybrid path.

## Why keep it

```text
the bounded expansion core is isolated and tested
the evidence adapter preserves paper/paragraph/sentence provenance
the experimental path is disabled by default
the decision model and guard have explicit test boundaries
```

This is enough for future offline work without committing the product to a
new retrieval default.

## Conditions to revisit

```text
1. build a current-corpus gold set with at least 50 human-reviewed queries
2. include at least 20 multi-hop, entity-bridge, and no-answer queries
3. run baseline / 1-hop / 2-hop with and without the decision model
4. report Recall@10, MRR, nDCG@10, latency and token/call cost
5. wire the provenance/entity guard into the experiment result
6. require an explicit human go decision before any production default change
```

No HTTP route, production default, or architecture change is authorized by this
report.
