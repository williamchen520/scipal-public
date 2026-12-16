# Worklog: code API write-DSN routing

> Date: 2026-12-16
> Branch: `fix/code-api-write-dsn`

## What was done

- Confirmed `scipal_code_reader` has SELECT only and write routes were using the read DSN.
- Split read/write DSN selection in `code_rag/api.py`; write routes now use `_write_dsn()` with `SCIPAL_CODE_WRITE_DSN` fallback to `SCIPAL_CODE_DSN`/read DSN.
- Added an optional `SCIPAL_CODE_WRITE_DSN` passthrough in `deploy/docker-compose.yml`.
- Created local role `scipal_code_writer` with least-privilege write grants on `code_rag`; credential stored only in `G:\runs\code_rag.env`.
- Restarted the local code API through `G:\runs\start_code_api.cmd`.

## Tests / verification

```text
tests.test_code_rag_api
tests.test_code_rag_service
tests.test_code_rag_authz
Ran 12 tests ... OK

writer role connection + rolled-back insert: ok, 0 probe rows
GET /health (with internal token): HTTP 200, ok=true
```

## Notes

- Existing `scipal_code_owner` was not modified.
- Production/staging deployments need to provide `SCIPAL_CODE_WRITE_DSN` or `SCIPAL_CODE_DSN` to use a writable role; fallback behavior is unchanged.
- The earlier external secret exposure still requires human credential rotation.
