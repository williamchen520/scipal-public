# Local CI Governance

> Date: 2026-12-23  
> Status: local gate is the authoritative fallback when GitHub Actions is unavailable

## Policy

```text
GitHub Actions is preferred when it can run.
The local full CI is the merge gate when hosted Actions is unavailable.
The local gate is not allowed to claim that remote checks ran.
```

## Authoritative gate

```powershell
python scripts\local_merge_gate.py
```

The command:

```text
requires a clean tracked working tree
runs the complete local CI, including the full unit test suite
binds the report to HEAD commit and tree
writes artifacts/local-merge-gate.json
```

Verify that an existing report still matches the current commit:

```powershell
python scripts\local_merge_gate.py --verify-only
```

`--skip-tests` is not a merge gate for code changes. It is only for
documentation-only or diagnostic work.

## Governance exceptions

When GitHub Actions cannot start, `GOVERNANCE-EXCEPTIONS.md` must state:

```text
remote checks did not run
the full local gate result
human approval of the merge
```

## Cost boundary

Private-repository hosted Actions minutes are billable. Self-hosted runners do
not consume hosted minutes. The repository already has some self-hosted
Windows workflows; hosted `ubuntu-latest` jobs remain the paid part.
