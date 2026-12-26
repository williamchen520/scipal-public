# Refactor: P2-2 — minimal regression coverage for thin services

[OVERWRITE_ALLOW]

## Why

The audit found modules with no test files (`services/data`, `pdf`, `ai`,
`platform`, `writing`, `ingest_quality`) and low regression coverage for
workflow, RAG control, and experiments.

## Implementation

Added `tests/test_service_regressions.py` covering:

```text
workflow spec loading + reference sanitization + empty topic rejection

data version manager registration, incremental params, sync task creation

rag_control Cohen's kappa + canonical finalization JSON

experiments planned-vs-actual deviation detection

AI envelope numbering + RAG citation validation

PDF annotation invalid-type guard

platform library secret-config rejection

ingest_quality reference/short paragraph filters

writing service prompt loading
```

## Verification

```text
tests.test_service_regressions: 10 tests, OK
```
