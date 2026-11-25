# Claim Evidence Audit

`GET /api/claims/<claim_id>/evidence-audit` audits the stored sentence evidence
for one claim without changing it.

## Checks

```text
has_evidence
has_support
has_opposition
all_anchored
strength_valid
no_duplicate_nodes
```

`ok` requires evidence, support, complete anchors, valid strength, and no
duplicate sentences. Lack of opposition is reported but does not by itself
block the audit.

## Rows

```text
evidence_id
sentence_id
paper_id
relation
strength
source_type
corpus_snapshot_id
quote
anchor: {status, page, bbox, char_start, char_end}
```

## UI

The Claims detail panel shows `EVIDENCE AUDIT PASS/BLOCKED`, counts, checks,
and per-row sentence/anchor details. Missing corpus anchors are visible rather
than silently ignored.
