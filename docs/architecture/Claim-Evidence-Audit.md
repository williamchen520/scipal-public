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

## Re-anchor candidates

For every missing anchor, the audit also returns read-only
`reanchor_candidates`, matched by normalized paper id + exact quote text in the
current corpus. It never writes `claim_card_evidence`; a human must review and
apply any re-anchor separately.

## Controlled writeback

```text
POST /api/claims/<claim_id>/evidence/<evidence_id>/reanchor
body: {"sentence_id": "..."}
```

The server re-loads the evidence quote and the candidate sentence, requires an
exact normalized quote match, then updates `paper_id/node_id` and appends an
`anchor_repaired` event. The client only selects a candidate; it cannot supply
an arbitrary anchor. Human action token is required.

## UI

The Claims detail panel shows `EVIDENCE AUDIT PASS/BLOCKED`, counts, checks,
and per-row sentence/anchor details. Missing corpus anchors are visible rather
than silently ignored.

## Canonical paper identity

`formal_gate.independent_papers` collapses versioned PMC aliases such as
`paper_PMC13399579_937f5057_xml` and `paper_PMC13399579` before counting. Two
evidence rows from the same paper must not satisfy the two-paper requirement.

## Evidence-gap disposition

Each claim can record exactly one disposition (latest append-only event):

```text
A. add independent evidence
B. weaken the claim
C. retire
```

`GET/POST /api/claims/<id>/disposition`; POST requires human action. The
choice does not automatically change scope/status.
