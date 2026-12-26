# Refactor: G2 — close empty capability SDD references

[OVERWRITE_ALLOW]

## Why

The authorization plan requires every capability to have a resolvable SDD
reference before authorization implementation starts. 14 capabilities were
missing `sdd`.

## Implementation

Mapped the 14 capabilities to existing SDD/architecture documents:

```text
claim evidence audit, formal scope, artifact center, KB bundle,
audit chain, data ownership, arbitration/proposal review, evidence ledger,
project workbench
```

Changed `capability_guard.py` so a missing `sdd` is an error rather than only
an advisory warning. Updated the capability manifest schema note.

## Verification

```text
capability_guard.py --json: errors=0, warnings=0
all 19 capabilities have non-empty sdd and tests
```
