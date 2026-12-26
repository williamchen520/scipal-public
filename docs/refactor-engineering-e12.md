# Refactor: E12 Knowledge Sedimentation Trigger, Dedup and Sharing

[OVERWRITE_ALLOW]

## Why

RAG, hypotheses, evidence and candidate skills existed, but there was no
common trigger threshold, duplicate merge policy or cross-project sharing
authorization contract.

## Implementation

```text
services/runtime/knowledge_sedimentation.py
  trigger_candidates() with min_support and human confirmation
  token similarity + structured duplicate detection
  deduplicate_candidates() preserving provenance
  owner-required sharing grants and revocation
  can_read_candidate() + search_candidates() visibility filter

tests/test_tool_inspection_memory.py
  repeated-source trigger and owner confirmation
  duplicate merge provenance
  cross-project owner grant/revoke and visibility
```

## Boundaries

```text
trigger emits candidates only
confirmation requires candidate owner
cross-project sharing requires explicit owner grant
dedup never drops evidence/source refs
```
