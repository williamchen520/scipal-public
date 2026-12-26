# Knowledge Sedimentation Trigger, Dedup and Sharing (E12)

`services/runtime/knowledge_sedimentation.py` provides the promotion gate and
sharing policy around candidate knowledge.

## Trigger

```text
SedimentationPolicy(min_support=2, duplicate_threshold=0.8)
```

`trigger_candidates()` groups observations by `(kind, pattern)` and emits a
candidate only when distinct source refs reach `min_support`. Candidates are
always `status=candidate` with `requires_human=true`; trigger never
auto-confirms knowledge. Owner confirmation is required and produces
`approved`/`rejected` status.

## Dedup and retrieval

```text
text_similarity()           token-set Jaccard
is_duplicate()              same kind + structured equality or text threshold
deduplicate_candidates()    merge evidence/source refs and merged_from
search_candidates()         text score + structured equality filtering
```

Duplicate merges preserve `source_refs`, `evidence_refs`, support count and
merged candidate ids.

## Cross-project sharing

```text
share_candidate()       requires actor_id == owner_id
revoke_grant()          requires owner_id
can_read_candidate()    same project or active share grant
search_candidates()     applies project visibility before ranking
```

Sharing grants are explicit, owner-issued and revocable. One project cannot
read another project's candidate without an active grant.
