# Hypothesis Evidence Export

## Command

```powershell
python scripts/export_hypothesis_evidence.py `
  --id hyp_... `
  --out exports/hypothesis.json `
  --artifact
```

Without `--artifact` it writes JSON only. With `--artifact` it also stores
`application/json` in `scipal_artifacts` and links a manifest `storage_ref`.

## Required disclosure

The payload contains:

```text
excluded_claim_count
ticket_excluded_count
excluded_claim_ids
ticket_excluded_claim_ids
summary.excluded
summary.stale_claim_count
```

This closes the disclosure gap where rejected/disputed claims disappeared from
the reader-facing artifact without a trace.

## Boundary

```text
export artifact starts as working/draft
promotion to formal still requires source claims + publication gate
```

## Smoke

```powershell
python scripts/export_hypothesis_evidence.py --id hyp_... --out tmp/evidence.json
```

Expected: JSON has `excluded_claim_count` even when the count is 0.
