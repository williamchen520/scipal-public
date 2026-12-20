# Approval Expiry Sweeper

`scripts/sweep_approvals.py` marks active human approvals whose `expires_at`
is in the past as `expired` and writes `human.approval.expired` audit events.

## Run

```powershell
python scripts/sweep_approvals.py --limit 100
```

The command uses the normal PostgreSQL DSN configuration:

```text
SCIPAL_CORE_DSN / SCIPAL_PG_DSN
```

## Scheduling

Run it from the deployment's scheduler or task runner, for example every
minute. The sweeper is idempotent for already-expired approvals.

## Behavior

```text
active + expires_at <= now -> expired
state=revoked / used      -> untouched
already expired           -> no duplicate transition
audit event               -> human.approval.expired
```
