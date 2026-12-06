# Audit and Trace Retention

## Trace events

- `trace_events` is partitioned by month.
- Retention: 90 days.
- Cleanup command (dry-run by default):

```text
python scripts/prune_trace_events.py --dsn-env SCIPAL_TRACE_DSN
python scripts/prune_trace_events.py --dsn-env SCIPAL_TRACE_DSN --apply
```

- The default partition is never dropped.
- Run monthly after the new partition is created.

## Audit events

`public.audit_events` is append-only. Do not delete rows to satisfy a retention
target.

Policy:

1. Hot: last 12 months stays in PostgreSQL.
2. Cold: older rows export `before_json` / `after_json` / `metadata` to object
   storage, then the row keeps only the envelope and a pointer.
3. The export and the field-nulling step are separate, reviewed operations.
4. Any deletion requires a legal/retention decision, not an automated cron.

This policy is the review checklist for future audit-retention work; the current
change does not delete audit rows.
