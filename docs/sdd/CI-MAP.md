# CI Map (2026-12-04)

## Workflows

| Workflow | Trigger | Runner | Timeout |
|---|---|---|---|
| `arch-guard` | PR paths | self-hosted Windows | 20m |
| `pr` | PR / dispatch | self-hosted Windows | 40m |
| `sdd-falsify` | PR paths / dev push / daily | self-hosted Windows | 10m |
| `executable-contract` | dev PR | ubuntu | default |
| `governance-gate` | PR opened/sync/labeled | ubuntu | default |
| `pr-template` | PR opened/edited/sync | ubuntu | default |
| `merge-queue` | merge_group | self-hosted Windows | default |
| `eval` | weekly / dispatch | self-hosted Windows | default |
| `perf-gate` | weekly / dispatch | self-hosted Windows | default |
| `pr-green-notifier` | check_suite | ubuntu | default |

## Problem

Three heavy self-hosted jobs (arch-guard 26 steps, pr tests, sdd-falsify) run
sequentially on one runner. Repeated pushes to the same PR create multiple
queued runs, so a single stale run can delay all later checks.

## Change

Added to the PR-triggered workflows:

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true
```

This cancels superseded runs for the same workflow/PR. It does not remove or
skip any gate.

## Next candidates (not done here)

- Move the three Ubuntu PR checks into one job to reduce queue entries.
- Add path filters to `executable-contract` only if skipped checks are accepted
  by branch protection.
- Do not merge arch-guard and pr tests until their check names are preserved.
