# Refactor: remove citation-intent SQLite backfill fixture

[OVERWRITE_ALLOW]

## Why

The citation-intent classifier is production code; its backfill migration was
SQLite-only test tooling.

## Impact

```text
deleted tests/support/citation_intent_schema.py
tests/test_citation_intent.py keeps classifier tests
removed SQLite backfill test
```

## Verification

```text
tests.test_citation_intent: 1 test, OK
local CI --skip-tests: LOCAL_CI_OK
```
