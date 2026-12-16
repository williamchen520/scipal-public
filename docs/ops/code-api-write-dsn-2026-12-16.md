# code API write-DSN routing (2026-12-16)

> Scope: local code-rag HTTP service (`127.0.0.1:5010`).
> Problem: write/audit routes used the read DSN. `scipal_code_reader` has SELECT only, so search-event logging, feedback, and execution audit writes could fail or be silently dropped.

## 1. Code changes

`code_rag/api.py` now distinguishes:

```text
_read_dsn()   SCIPAL_CODE_READ_DSN / SCIPAL_CODE_DSN
_write_dsn()  SCIPAL_CODE_WRITE_DSN / SCIPAL_CODE_DSN / read DSN
```

Write routes use `_write_dsn()`:

- search-event logging in the search route
- `/libraries/<id>/feedback`
- `/libraries/<id>/executions`

Read routes keep using the read DSN.

Write routes fail closed with HTTP 503 when no write DSN is configured.
For an intentional temporary legacy setup, `SCIPAL_CODE_ALLOW_READER_WRITE=1`
opts into falling back to the read DSN. `/health` exposes
`write_dsn_configured` and `write_dsn_source` (without credential values).

`deploy/docker-compose.yml` now forwards the optional `SCIPAL_CODE_WRITE_DSN` variable to the production `code-api` service.

## 2. Local database credentials

A dedicated least-privilege role was created in `scipal_code`:

```text
scipal_code_writer
  USAGE on schema code_rag
  SELECT/INSERT/UPDATE/DELETE on code_rag tables
  USAGE/SELECT on code_rag sequences
```

No password is recorded in this report or in the repository. The generated credential is stored only in the local deployment env file `G:\runs\code_rag.env`, outside the repo. Existing `scipal_code_owner` credentials were not changed.

Local code API env now has:

```text
SCIPAL_CODE_READ_DSN
SCIPAL_CODE_WRITE_DSN
SCIPAL_INTERNAL_TOKEN
```

## 3. Verification

- Unit tests:

```text
tests.test_code_rag_api
tests.test_code_rag_service
tests.test_code_rag_authz
Ran 12 tests ... OK
```

New tests cover write-route DSN selection and search-event write DSN selection.
- Writer role connected successfully and a test insert into `code_rag.search_events` was rolled back; probe left 0 rows.
- Code API restarted through `G:\runs\start_code_api.cmd`.
- Health check:

```text
GET /health with X-SCIPAL-Internal-Token -> HTTP 200
ok: true, degraded: false, embedding_coverage: 1.0, missing_embeddings: 0
```

## 4. Deployment note

Production/staging must provide `SCIPAL_CODE_WRITE_DSN` (or `SCIPAL_CODE_DSN`) for write routes to use a writable role. Without it, write routes fail closed with 503; the read-DSN fallback is only enabled explicitly with `SCIPAL_CODE_ALLOW_READER_WRITE=1`.

The earlier exposed external credentials still require human rotation.
