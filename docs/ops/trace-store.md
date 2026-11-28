# Trace Store Operations

## Database

```text
database: scipal_trace
owner: scipal
writer: scipal_trace_writer
reader: scipal_trace_reader
```

## Schema

```powershell
docker exec -i scipal-pg psql -U scipal -d scipal_trace < deploy/trace/001_trace_events.sql
```

## DSNs

Stored only in deployment env, never in git:

```text
SCIPAL_TRACE_DSN
SCIPAL_TRACE_READER_DSN
```

## Permissions

```text
writer: INSERT + SELECT on trace_events (SELECT for ON CONFLICT)
reader: SELECT on trace_events
no UPDATE/DELETE in application roles
```

## Verify

```powershell
docker exec scipal-pg psql -U scipal -d scipal_trace -c "\dt"
docker exec scipal-pg psql -U scipal -d scipal_trace -c "\d+ trace_events"
```

## Notes

```text
monthly partition + default partition
90-day trace retention / 7-day JSONL retention:

```powershell
python scripts/trace_retention.py           # dry-run
python scripts/trace_retention.py --apply   # delete
```

B-lite: same PostgreSQL server, separate database
move to a separate instance by changing SCIPAL_TRACE_DSN only
```
