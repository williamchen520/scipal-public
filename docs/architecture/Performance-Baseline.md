# Performance Baseline (draft)

> Status: historical measurements, not yet a release gate.
> Purpose: define what a baseline must contain before it can block a release.

## What counts as a baseline

A baseline is only valid with all of:

```text
endpoint + method
query set / n
top_k and retrieval config
hardware / model device
git SHA
date
P50, P95, error rate
```

A number without those fields is an anecdote, not a baseline.

## Historical observations

These are recorded measurements, not frozen SLOs and not cross-comparable:
`eval/results/sentence_20_query.json` and `sentence_20_query_mapped.json`
contain P50/P95 values for sentence and paragraph systems. They were produced
by an experiment, not by the current production stack.

CodeRAG has separate measurements, including a known-failing 1M file-tree P95
of 6,149.6 ms in `docs/architecture/CodeRAG-1M-filetree.md`. That number must
not be presented as a product SLO.

## Proposed core baseline

The first baseline should cover:

| Endpoint | Workload | Gate |
|---|---|---|
| `POST /api/evidence/search` | top_k=10, fixed 12 complex questions | P95 <= 2s warm |
| `POST /api/qa/ask` | fixed 10 questions, citation check on | P95 recorded, no gate yet |
| `GET /api/papers/<id>` | 20 known IDs | P95 <= 500ms |
| `GET /api/health` | 100 sequential checks | P95 <= 100ms |

## How to measure

```bash
python eval/latency_eval.py
```

Record the output under `eval/results/` with a name containing the date and
git SHA. Do not overwrite the previous baseline.

## Promotion rule

A baseline becomes a CI gate only after:

```text
1. the runner is stable
2. the query set and DB snapshot are fixed
3. at least 3 consecutive runs are within the threshold
4. a failure has a documented triage path (not an automatic rollback)
```

Until then, it is diagnostic only.
