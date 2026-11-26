# Claim Coverage Audit (2026-11-26)

Read-only snapshot of real claims before project-level release.

```text
claims=16
full_chain=3
with_missing_anchor=10
with_missing_snapshot=9
```

## Full chain

```text
claim_hcc_triple_os
claim_hcc_dtace_haic
```

## Not yet full chain

The remaining real claims still have at least one of:

```text
missing_anchor > 0
corpus_snapshot_id = NULL
scope != formal
status != accepted
```

This is a coverage gap, not a publication-gate bug.

## Consequence

Artifact-level DOI publication is proven.

Project-level Zenodo release must not claim that every claim is verified; it must
state that the release is a research preview with two end-to-end validated
claims.
