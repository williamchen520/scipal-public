# Refactor: P1-3 — docs RAG PDF and web ingestion

[OVERWRITE_ALLOW]

## Why

`docs_rag` only discovered Markdown files, so tool manuals stored as PDF or
web pages could not enter the independent documentation index.

## Implementation

```text
docs_rag/extract.py
  Markdown, PDF (pypdf), HTML (stdlib HTMLParser) extraction
  HTML title capture and script/style exclusion
  fetch_url() for HTTP(S) HTML or PDF pages
  title/summary fallback for non-Markdown sources

docs_rag/ingest.py
  doc_files() discovers .md, .pdf, .html, .htm
  --url appendable web source ingestion
  source_url persisted for remote pages

docs_rag/README.md
  document supported sources and --url example
```

## Verification

```text
tests.test_docs_rag_extract: 5 tests, OK
tests.test_docs_rag_chunking + tests.test_docs_rag_filters: 4 tests, OK
```
