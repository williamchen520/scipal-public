# Local CI Governance Plan

> Date: 2026-12-23  
> Scope: local merge gate and GitHub-independent governance fallback

## Why

GitHub Actions is unavailable for private-repository hosted minutes. We
should not treat an unavailable remote check as a successful check, nor let
the project depend on hosted Actions for correctness.

## Plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| G1 | Full local merge gate | `scripts/local_merge_gate.py` | clean-tree, full CI, commit/tree-bound report | P0 | DONE |
| G2 | Local governance policy | `docs/ops/Local-CI-Governance.md` | clearly separates remote checks, local full CI and exceptions | P0 | DONE |
| G3 | Hosted workflow cost fallback | map or disable paid hosted jobs when needed | no silent claim that remote checks ran | P1 | PENDING |

## Boundary

```text
local full gate: required for code changes
--skip-tests: documentation/diagnostic only
GitHub Actions: preferred when available, not a correctness dependency
```
