# Refactor: G1 — remove all import cycles

[OVERWRITE_ALLOW]
[BULK_CHANGE_APPROVED]

## Why

The authorization plan gates implementation on zero import cycles. The
repository had 6 remaining cycles.

## Implementation

```text
db.pg_pool <-> observability.trace_store/tracing
  tracing installs a DB span factory on pg_pool; pg_pool no longer imports tracing

claims.pg_write <-> claims.service
  shared event/constants moved to claims.common
  formal_gate moved to claims.formal_gate
  pg_write imports neutral modules

agents.bio_code <-> dsh_acp/ts_agent
  shared contracts/local provider moved to bio_code_contracts
  dsh_acp/ts_agent import contracts; bio_code remains the factory

search.hybrid_search <-> pg_paragraph_retriever <-> reranker
  removed the reranker __main__ demo import of hybrid_search

search.agentic_search <-> unified_retriever
  entity extraction moved to search.entity_extraction
  both retrievers import the neutral helper

pipeline/imports registry cycle
  JATS parser moved to imports.jats_parser
  builtin and paper_lane share the neutral parser module
```

## Verification

```text
import-map cycles: 6 -> 0
internal imports: 1359 -> 1345
targeted tests: 47 tests, OK
```
