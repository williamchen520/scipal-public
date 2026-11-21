# Governance Exceptions

This file records process exceptions that cannot be repaired retroactively.
An exception is not a code failure and is not a green gate.

## #1129 — webhook alerting merged with red `gate`

- Date: 2026-11-20
- PR: https://github.com/williamchen520/sci-pal/pull/1129
- Merge commit: `38d6417`
- Status: accepted exception, recorded
- Human approval: merge approved in the 2026-11-20 session
- Gate result: `failure`
- Cause: adding `services/observability/` triggered the physical-moat rule; the
  `governance-approved` label was added only after the merge.
- Why it cannot be repaired: GitHub rejects reopening a merged PR (HTTP 422),
  and rerunning the workflow reuses the original event payload, so the label
  is not visible to the original run.
- Mitigation: the label and an explanatory comment are attached to #1129;
  Rule 11 in `.dsh_rules` now requires the label before the synchronize event
  and a green gate before merge.
- Code status: webhook implementation was verified end-to-end against a local
  HTTP receiver (`http_5xx` and `auth_probe` payloads received).

## Future physical-moat checklist

```text
[ ] human "批准执行"
[ ] add governance-approved label
[ ] trigger synchronize (push a commit)
[ ] wait for green governance gate
[ ] human "批准合并"
[ ] merge
```

Do not add a label and merge in the same step without a new event.
