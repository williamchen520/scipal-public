# SAG2 Decision-Model Ablation — 2026-12-22

> Status: 2-query pilot; no quality gain observed  
> Scope: local decision model vs no decision model on the compatible SAG2 set

## Method

```text
gold: eval/gold/sag2_literature_compatible.jsonl
limit: 2
top-k: 10
initial pool: 10
systems: hybrid baseline, hybrid_sag2 1-hop, hybrid_sag2 2-hop
```

The decision model is `services/search/sag2_decision.py`. It receives only
candidate IDs/text and public literature evidence, and returns a bounded score
map. It does not approve evidence.

## Result

```text
hybrid_baseline  recall@10 0.5
hybrid_sag2_1hop recall@10 0.5 (decision calls 6)
hybrid_sag2_2hop recall@10 0.5 (decision calls 8)
without decision model: 1-hop / 2-hop also 0.5
```

Raw files:

```text
eval/results/sag2_compare_decision_pilot.json
eval/results/sag2_compare_no_decision_pilot.json
```

## Limits

```text
2 queries only
no latency or token accounting
decision model did not change quality in this pilot
a larger sample is required before L6
```
