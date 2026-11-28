# Artifact KB Bundle — Formal Scheme

## Decision

Canonical artifact is JSON. Human-facing renditions are optional. PDF is never
an arbitration input or intermediate.

```text
Canonical:
  manifest + JSON payload + revisions

KB entry:
  artifact.json  (lossless canonical record)
  artifact.md    (human-readable note)
  citation.txt   (stable citation)

External renditions:
  DOCX
  PDF
```

## Why JSON is canonical

- lossless
- stable ids: `artifact_id`, `claim_id`, `evidence_id`
- hash / gate / audit fields survive
- machine import and re-validation possible

## Why Markdown accompanies JSON

Most personal knowledge tools are Markdown-first. JSON alone is hard to read,
annotate, and link. The Markdown note is a derived, non-authoritative view.

Recommended frontmatter:

```yaml
---
scipal_artifact_id: art_...
scipal_claim_id: claim_...
scipal_content_hash: ...
scipal_citation: ...
scipal_publication_gate: pass
---
```

## KB bundle contract

`GET /api/artifacts/<id>/kb` returns a ZIP only when the publication gate is
PASS:

```text
artifact.json
artifact.md
citation.txt
README.md
```

### artifact.json

```json
{
  "schema_version": 1,
  "manifest": {},
  "payload": {},
  "publication": {},
  "revisions": []
}
```

### artifact.md

Human-readable sign-off note. It is regenerated; it is not a revision and must
not be edited as the source of truth.

### Exclusions

```text
PDF is not in the KB bundle by default.
DOCX is not in the KB bundle by default.
PDF/DOCX can be generated separately for external collaboration.
```

## Import rules

```text
1. Import artifact.json as the canonical record.
2. Import artifact.md as the human note/index.
3. Never treat artifact.md as the source of truth.
4. Never use PDF as an arbitration input.
5. Keep artifact_id/claim_id/hash for deduplication.
```

## Gate

```text
publication gate BLOCKED -> 409
publication gate PASS    -> bundle
```

No bundle can be built from a working or contested artifact.

## Versioning

```text
artifact revisions are canonical
KB bundle is derived, not versioned
regenerate bundle after revisions/restoration
```

## Implementation status

```text
M3.2 KB bundle: pending dependency #1315 (markdown/docx renditions)
```
