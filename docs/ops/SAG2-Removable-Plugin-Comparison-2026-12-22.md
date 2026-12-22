# SAG2 Removable Plugin Comparison — 2026-12-22

> Status: minimal local comparison; opt-in plugin; not production  
> Scope: 5 queries from `rebuild_20`, 100-paper corpus, top-k = 10

## Plugin boundary

```text
plugins/adapters/retriever_sag2_hybrid.py
plugins/manifests/retriever_sag2_hybrid.yaml
```

The plugin is discovered only through the existing retriever plugin contract.
It does not add a route, change `ARCHITECTURE.json`, or alter the default
retrieval path. Removing the two files removes the experiment.

The experiment is opt-in:

```text
retriever-sag2-hybrid
```

## Minimal comparison

```text
dataset: eval/plugins/sag2_retriever_queries.json
cases: 5
corpus: 100 current-corpus papers
top-k: 10
baseline: retriever-hybrid
variant: retriever-sag2-hybrid (2 expansion rounds)
```

| System | Recall@10 | MRR | nDCG@10 | Avg latency (ms) |
|---|---:|---:|---:|---:|
| retriever-hybrid | 1.0 | 1.0 | 1.0 | 17079.8 |
| retriever-sag2-hybrid | 1.0 | 1.0 | 1.0 | 16847.0 |

Raw output:

```text
eval/results/sag2_plugin_bench.jsonl
```

## Interpretation

```text
both systems reached perfect metrics on these five queries
the baseline is saturated on this tiny case set
no quality gain was observed; latency is not a quality conclusion
at this sample size latency differences are not reliable
five cases are enough for a plugin smoke test, not a quality conclusion
```

## Dependency

The local PG-only HybridSearch path needs the small license-attachment guard
fixed in PR #2011 before this comparison runs without a shim. The plugin
experiment itself has no SQLite dependency and contains no monkeypatch.

## Boundary

```text
no production default
no main route
no architecture change
plugin is removable
not merged
```
