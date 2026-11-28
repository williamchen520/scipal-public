# CI Enforcement

## Status

```text
GitHub Free private repository: branch protection / rulesets unavailable
sdd-pipeline-falsify: runs, but not a server-side required check
```

## Fallback

```text
python scripts/merge_gate.py --repo williamchen520/sci-pal --pr <number>
```

It is read-only: PASS/FAIL based on the PR head's `sdd-pipeline-falsify`
conclusion. It does not merge and cannot prevent a human from using the GitHub
UI.

## Decision

This is a process gate, not a physical gate. Upgrade to GitHub Pro or move the
repository to an eligible plan if physical enforcement is required.
