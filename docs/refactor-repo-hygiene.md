# Refactor: P2-3 — repository hygiene

[OVERWRITE_ALLOW]
[BULK_CHANGE_APPROVED]

## Why

The audit identified 93.2MB of tracked paper figures, an empty `indexes/`
package, fragmented script navigation, and stale audit metrics.

## Implementation

```text
images/ (376 PNG, 93.2MB)
  moved out of Git to local data/images/
  images/ added to .gitignore
  NOTICE and THIRD_PARTY_LICENSES updated

indexes/
  removed empty package

scripts/README.md
  added navigation between gates, generators, data collection, workers,
  and retrieval utilities

docs/audits/2026-12-25-module-audit-reconciliation.md
  records current metrics and resolved audit items
```

## Verification

```text
images files remaining in Git: 0
indexes/: removed
current local images archive: data/images/ (376 files)
```
