# Unified Ingestion Plan

> Status: P0 in progress.
> Scope: DSH -> SciPal and SciPal frontend -> SciPal share one ingestion path.
> This plan does not add a new route; `/api/imports` already exists.

## 1. Problem

Two entry points currently carry logic that belongs to the server:

```text
DSH
  paper_import_local(paths)      -> /api/imports/local
  host path is not visible in container

SciPal frontend
  upload                         -> /api/imports/upload
  ImportSession exists, but repair/state/metadata are incomplete
```

Observed failures:

```text
401 from download_and_index, no actionable auth hint
host path C:\... becomes /app/C:\...
PMC HTML abstract footer -> quarantine, although body parsed
JATS parser drops DOI and year
paper_code_links empty even when a naive repo link was extracted
```

## 2. Target contract

```text
DSH            SciPal frontend
  |                  |
  +---- POST /api/imports/upload ----+
                     |
                     v
              ImportSession
                -> detect
                -> parse
                -> quality report
                -> build
                -> index
                -> review
```

Rules:

```text
client sends bytes or DOI/URL, never a host path
server owns staging and path mapping
same endpoint for DSH and frontend
same ImportSession state machine
401 must explain which token is missing
```

## 3. Phases

### P0 — protocol and DSH upload

| ID | Task | Acceptance | Status |
|---|---|---|---|
| P0.1 | `paper_import_local` reads file bytes and posts multipart to `/api/imports/upload` | DSH can import a host file without `/app` path mapping | DONE |
| P0.2 | 401 response includes actionable auth hint | caller sees which env var/token to set | DONE |
| P0.3 | Add tests for multipart and 401 hint | tests do not hit the network | DONE |
| P0.4 | Update MCP tool description and plan | no stale "local path" claim | DONE |

### P1 — state and repair

| ID | Task | Acceptance |
|---|---|---|
| P1.1 | Per-item stage/error code | `GET /api/imports/<id>` returns `stage`, `error_code` |
| P1.2 | `quarantined -> needs_review` | missing abstract/DOI can be corrected without re-upload |
| P1.3 | Metadata correction endpoint | DOI/year/abstract update is audited |
| P1.4 | Dedupe by DOI/hash | re-import updates source, does not create duplicate paper |

### P2 — quality and UI

| ID | Task | Acceptance |
|---|---|---|
| P2.1 | JATS extract DOI/pub-date | imported paper has DOI/year |
| P2.2 | Code-link confidence | no NCBI footer false positive |
| P2.3 | Frontend import timeline | user sees each item and can retry |
| P2.4 | Batch import / P7 tracking | batch -> item -> finding linked |

### P3 — consolidation

| ID | Task | Acceptance | Status |
|---|---|---|---|
| P3.1 | Canonical upload entry | `/api/imports/upload` is the only documented entry | DONE |
| P3.2 | Auth + deprecation headers | 401 has `code` + `hint`; legacy entries return `Deprecation` | DONE |
| P3.3 | Source-specific adapters | HTML meta/selector abstract; JATS DOI/year; PDF path unchanged | DONE |
| P3.4 | Paper library | `lib_papers` literature library; legacy IDs normalized | DONE |
| P3.5 | Dedupe + backfill | DOI + content hash + source_uri; old PVTT records backfilled | DONE |
| P3.6 | Frontend history / validation | history, validation, 3→30s backoff; manual E2E checklist | DONE |
| P3.7 | Full-green notifier | check_suite -> comment/webhook; no approval/merge | DONE |

## 4. Non-goals

```text
do not bypass quality gates
do not write directly into papers from the client
do not add a second import API
do not make the frontend know container paths
```

## 5. Human gates

P0 changes MCP client code and tests only; no `ARCHITECTURE.json`, no route change.

P1.3 metadata correction and P2.4 batch tracking need a specific write-path review.

## 6. Verification baseline

```text
DSH -> host file -> upload -> ImportSession -> paper_id
no manual path translation
no 401 without a hint
no duplicate paper on re-import
```

## 7. Current evidence

The two PVTT papers were imported through the independent loop:

```text
POST /api/imports/local -> ImportSession -> paper lane
paper_import_f498b6d8ffee  76 paragraphs / 249 sentences
paper_import_6fbee1845bc9  51 paragraphs / 178 sentences
```

The local-path step required manual `/app/data/...` mapping. P0.1 removes that.
