# SAG2 Literature RAG Baseline — 2026-12-22

> Status: L2 baseline on a current-corpus-compatible legacy mapping  
> Corpus: `scipal_rebuild` via the local SciPal API  
> Unit: paragraph evidence; no rerank; top-k = 10

## Query set

```text
source: eval/gold/seed_100.jsonl
mapping: legacy IDs -> current paper/paragraph/sentence IDs
compatible rows: 80
answerable rows with evidence: 76
refusal rows: 4

review_status:
  legacy_curated: 14
  auto_candidate: 66
multi_hop: 1
```

The reviewed 50-query set from L1.2 uses legacy corpus IDs and is not
compatible with the current `scipal_rebuild` corpus. The compatible mapping is
therefore a **provisional** baseline set, not a replacement for a fresh
human-reviewed gold set.

## Results

| Baseline | Questions | Recall@10 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| PostgreSQL lexical (`pg_fts_rank_cd`) | 76 | 0.1316 | 0.1250 | 0.1267 |
| Current hybrid API | 76 | 0.5592 | 0.4213 | 0.4498 |

Hybrid supplementary metrics:

```text
refusal_total: 4
refusal_accuracy: 0.0
section_recall@10: 0.7368
paragraph_recall@10: 0.6579
paragraph_sentence_recall@10: 0.6053
```

Raw files:

```text
eval/results/sag2_baseline_fts.json
eval/results/sag2_baseline_hybrid.json
```

## Interpretation

```text
hybrid is clearly stronger than lexical-only on this set
lexical-only is not sufficient as the SAG2 initial candidate pool
the refusal subset is small and currently has 0.0 refusal accuracy
the set is mostly auto_candidate and has only 1 multi_hop query
```

These results are a baseline, not a SAG2 win: SAG2 still needs L3/L4 and a
reviewed query set before any production decision.

## Reproduction

```powershell
# Current-corpus-compatible mapping
python scripts/remap_sag2_gold.py `
  --source eval/gold/seed_100.jsonl `
  --output eval/gold/sag2_literature_compatible.jsonl `
  --summary eval/gold/sag2_literature_compatible.summary.json `
  --pg-dsn $env:SCIPAL_EVAL_PG_DSN

# Lexical baseline
python eval/sag2_fts_eval.py `
  --gold eval/gold/sag2_literature_compatible.jsonl `
  --pg-dsn $env:SCIPAL_EVAL_PG_DSN

# Hybrid baseline (requires a running local SciPal API)
python eval/retrieval_eval.py `
  --gold eval/gold/sag2_literature_compatible.jsonl `
  --base-url http://127.0.0.1:5000 `
  --pg-dsn $env:SCIPAL_EVAL_PG_DSN `
  --output eval/results/sag2_baseline_hybrid.json
```
