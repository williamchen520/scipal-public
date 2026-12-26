# Refactor: replace protocol SQLite service with memory implementation

[OVERWRITE_ALLOW]

## Why

The protocol test service created SQLite tables for protocols, runs and
attachments. Production protocol storage is PostgreSQL-backed.

## Impact

```text
tests/support/protocol_service_memory.py added
tests/support_sqlite_protocol_service.py deleted
protocol tests use memory ProtocolService
protocol registry file restored for experiment protocol checks
```

## Verification

```text
protocol focused tests: 27 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
