# R4 cross-schema write baseline

`cross-schema-write-baseline.json` freezes the current 15 findings.
`--fail` now blocks only **new** path/table/kind counts.

## Buckets

| Bucket | Meaning |
|---|---|
| `unqualified_same_domain` | Same domain, table name not schema-qualified. Cosmetic; not a cross-domain write. |
| `cross_domain_write` | Service writes a table owned by another domain. Must go through a service/port or be exempted. |
| `route_write` | Route writes a table directly. Must move to a service. |

## Current accepted findings

```text
15 total
  13 unqualified_same_domain
  2 cross_domain_write
  0 route_write
```

The ticket R4 reported 16 cross-domain writes at file level. The scanner
counts SQL occurrences, so the same file/table can appear multiple times.

Domain-owned public tables are now mapped explicitly:

```text
review        -> evidence_rows
rag_control   -> rag_evidence
observability -> trace_events
```

A different domain writing those tables is still reported.

## Exemptions / next work

- `services/evidence/reanchor.py` -> `claims.*`: cross-domain; needs a claims port.
- `services/hypothesis/candidates.py` -> `claims.*`: cross-domain; needs a claims port.
- `services/review/*` -> `evidence_rows`: review owns this write path; decide port or exemption.
- `services/rag_control/*` -> `rag_evidence`: rag_control owns the ledger.
- `services/proposals/viewpoint_outbox.py` -> publication tables: needs publication port.
- `routes/webhooks.py` -> `public.h5_webhook_delivery`: route should move to a service.

No entry is claimed as fixed. The baseline only prevents growth.
