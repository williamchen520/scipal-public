# Artifact Center

## Route

```text
/artifacts.html
```

## What it shows

```text
artifact list
  class / scope / state / storage_mode
  filters: state, scope, class

artifact detail
  content_hash / storage_ref / source claims
  publication gate checks
  citation string when passing
  payload preview and download

human actions
  set scope=formal
  promote to accepted
  refresh publication gate
```

## API used

```text
GET  /api/artifacts
GET  /api/artifacts/<id>
GET  /api/artifacts/<id>/export
GET  /api/artifacts/<id>/payload
POST /api/artifacts/<id>/scope
POST /api/artifacts/<id>/promote
```

Writes require:

```text
X-SCIPAL-Human-Action: <SCIPAL_HUMAN_ACTION_TOKEN>
```

## Boundary

```text
scope=formal is not publication
publication still requires all publication_checks
promote does not bypass source claim / payload checks
```

## Source chain

For review-generated artifacts, the payload contains `source=review` and
`review_id`. Artifact Center shows:

```text
review -> /reviews.html?review=<review_id>
claims -> /claims.html
evidence ids
```

If the payload is not JSON or has no explicit source, the panel says
`无显式来源链`; nothing is inferred.
