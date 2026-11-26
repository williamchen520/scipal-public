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

## After batch repair

Applied 5 exact candidates and set snapshot `corpus-2026-11-18` for:

```text
claim_sbrt_ici_watch
claim_lenvatinib_vs_bev_uncertain
claim_fabp5_immune
claim_tcsp_prognosis
claim_hdv_hcc_signature
```

Coverage change:

```text
before: missing_anchor=10  missing_snapshot=9
 after: missing_anchor=6   missing_snapshot=4
```

Remaining missing-anchor claims:

```text
claim_test                       synthetic, no candidate
claim_formal_c65daef8            synthetic, no candidate
claim_sbrt_ici_watch             1/2 no candidate
claim_hcc_ici_rechallenge        4/4 no candidate
claim_rt_immunomodulation_gap    1/1 no candidate
claim_hcc_time_immunosuppressive 1/1 no candidate
```

No claim was formalized or accepted by this batch. The one-paper claims still
fail the independent-papers check.

## Claim weakening (B)

The following claims were rewritten to statements directly supported by their
existing evidence. Scope/status were not promoted.

```text
claim_sbrt_ici_watch
  -> CR + watch-and-wait is exploratory, not a recommendation

claim_hcc_ici_rechallenge
  -> evidence mostly retrospective; irAE/fatal irAE tradeoff explicit

claim_hcc_time_immunosuppressive
  -> single-cell/transcriptomic signal; needs independent cohorts
```

No claim was formalized or accepted by this step.

## Single-paper claims (B)

Weakened to single-study language and moved to `revised` / `revise`:

```text
claim_fabp5_immune
claim_tcsp_prognosis
claim_hdv_hcc_signature
```

Not formalized; independent validation still required.

## Synthetic cleanup

Deleted from `lib_ws_default` after JSON backup:

```text
claim_test
claim_formal_c65daef8
claim_scope_25d85ab7
claim_scope_d593c19c
claim_scope_e45e6988
claim_da39a3ee5e6b
```

Backup:

```text
reports/synthetic-claims-backup-2026-11-26.json
```

Final real coverage:

```text
claims=10
full_chain=2
with_missing_anchor=4
with_missing_snapshot=3
```

Remaining missing-anchor claims:

```text
claim_sbrt_ici_watch
claim_hcc_ici_rechallenge
claim_rt_immunomodulation_gap
claim_hcc_time_immunosuppressive
```
