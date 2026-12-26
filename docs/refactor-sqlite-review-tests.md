# Refactor: remove SQLite review tests after PostgreSQL coverage

[OVERWRITE_ALLOW]

## Why

PostgreSQL systematic review tests were added in PR #2101. The remaining
SQLite review suites therefore tested retired fixtures rather than the
production review backend.

## Impact

```text
deleted SQLite review suites:
  test_docx_report.py
  test_import_records.py
  test_pdf_report.py
  test_review_brief.py
  test_review_export.py
  test_review_report.py
  test_systematic_review.py
  test_watch_review_link.py
  support/review_schema.py

kept pure heuristic tests:
  risk-of-bias assess/overall
  PICO extraction
```

PostgreSQL review behavior remains covered by:

```text
tests/test_review_systematic_pg.py
```

## Verification

```text
full local gate: LOCAL_MERGE_GATE_OK
```
