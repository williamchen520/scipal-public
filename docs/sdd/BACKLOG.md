# SDD Backlog

> Status: intentionally deferred. These are real gaps, not completed work.
> Updated: 2026-11-21.

## B1 — Promote risk_scan to blocking

```text
status:      OPEN
owner:       human
priority:    P0
deadline:    2026-11-28
```

Acceptance:

```text
- one week of advisory runs
- false-positive review recorded
- destructive / secrets become blocking
- auth / tenant become blocking after a second review
- exception path documented
```

Reference: `CHANGE-RISK-PLAN.md`.

## B2 — Enable the systemd timer on a real host

```text
status:      OPEN
owner:       operator
priority:    P0
```

Acceptance:

```text
systemctl is-enabled scipal-alert-health.timer  -> enabled
systemctl list-timers --all | grep scipal       -> one entry with NEXT/LAST
journalctl -u scipal-alert-health.service -n 20 -> recent run
```

The repository only ships the unit files; it cannot prove the host state.

## B3 — Run a rollback drill

```text
status:      OPEN
owner:       human + operator
priority:    P0
cadence:     quarterly
```

Acceptance:

```text
- a real rollback was executed, not just documented
- /api/health and one read-only query passed after rollback
- recovery time recorded
- failure points recorded
- docs/drills/YYYY-QN-rollback.md exists
```

Reference: `RUNBOOK.md` section 4.

## B4 — Add the rule sunset process

```text
status:      OPEN
owner:       human
priority:    P1
```

Acceptance:

```text
- a rule can be retired when it has no hits for 12 months
- superseded/duplicate rules can be retired
- retirement record links the replacement rule or ADR
- retired check and test are removed together
```

Reference: `SDD-DEVELOPMENT.md` section 9.

## B5 — External blind-spot review

```text
status:      OPEN
owner:       human
priority:    P1
cadence:     one hour per quarter
```

Acceptance:

```text
- a software engineer reviews one change without writing code
- at least one missing risk domain is recorded
- the missing domain becomes a checklist item or check
```

## B6 — Retrieval P95 promotion

```text
status:      DEFERRED
owner:       human
priority:    P2
```

Current state:

```text
health P95 is a CI gate (500ms)
retrieval P95 is diagnostic (~29s locally)
```

Promote only after the model, DB snapshot, host, and query set are fixed.
