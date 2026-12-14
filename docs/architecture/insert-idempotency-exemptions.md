# INSERT Idempotency Exemptions (H4)

Last updated: 2026-12-02.

The H4 baseline counts static `INSERT` statements without `ON CONFLICT`.
That count alone cannot express retry safety, because many inserts use
caller-generated IDs or append-only history.

This file splits the baseline into honest buckets. It is a record of
accepted debt, not a claim that every statement was rewritten.

## Buckets

| Bucket | Meaning | SQL fix? |
|---|---|---|
| `append-only/history` | Audit/event rows; a retry must not silently merge distinct historical events. | No |
| `one row per run/attempt` | `rag_runs`, `experiment_runs`, `watch_runs`, `ingest_sessions`, etc. Each attempt is a new fact. | No |
| `protected by API Idempotency-Key or state replay` | Endpoint already replays the stored response, or the row is created once behind a state transition. | No |
| `caller-generated id; requires API Idempotency-Key` | Retry safety must be implemented by the endpoint, not by a SQL conflict target. | Not yet |

`docs/architecture/insert-idempotency-exemptions.json` is the machine-readable
list. `scripts/check_insert_idempotency.py --json` reports:

```text
debt      = current static baseline
exempt    = rows assigned a bucket above
actionable= debt - exempt
```

## Current state

```text
debt       97
exempt     97
actionable  0
```

`actionable 0` means “no remaining statement for which a SQL conflict target
is the right fix”. It does **not** mean every endpoint is retry-safe.

## Already protected by API Idempotency-Key

```text
POST /api/claim-proposals/drafts
POST /api/rag/runs/<run_id>/evidence
POST /api/rag/runs/<run_id>/artifacts
POST /api/rag/multi/<id>/adjudications
POST /api/rag/multi/<id>/conflicts
```

## Still requiring an API key (accepted debt)

Examples from the JSON:

```text
services/notes/pg_service.py            notes
services/watch/pg_writes.py             watch_profiles / watch_runs
services/protocols/*                    protocol_* / *_run_files
services/imports/session.py             import_sessions / import_items
services/hypothesis/*                   hypotheses / mechanisms / assessments
services/artifacts/viewpoints.py        publication.viewpoint_entries
```

Each of these needs a caller-supplied key (or a natural business key) before
the INSERT can be made retry-safe. They are intentionally not hidden behind
`ON CONFLICT DO NOTHING`.

## Rule for new code

A new non-idempotent INSERT must either:

1. add a real conflict target, or
2. add a row here with a bucket and a reason.

The guard fails on any new file/table count above the baseline.
