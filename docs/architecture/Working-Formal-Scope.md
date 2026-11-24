# Working vs Formal Scope

## Rule

```text
Working: explore, summarize, read code, collect support/oppose
  cannot be accepted
  no H5 required
  not for external citation

Formal: claim/artifact intended to be defended externally
  can only be accepted after gate
  H5 is required only when evidence is contested
```

## Default

```text
claim_cards.scope    = working
artifact_manifest.scope = working
```

Existing rows were backfilled to `working`. They were never through a formal
gate, so calling them formal would be false.

## Claim lifecycle

```text
working draft -> retired
formal draft  -> formal gate -> accepted
formal draft  -> formal gate -> rejected/revised/contested
```

`accept` on a working claim is rejected by the service.

## Formal gate checklist

```text
claim_text non-empty
scope = formal
at least 1 evidence row
arbitration ticket is none or resolved
```

Unresolved H5 states:

```text
pending / reviewing / disputed -> gate false
accepted_main / accepted_side / rejected_rerun / none -> allowed
```

Conflict auto-open:

```text
supports > 0 and opposes > 0 and ticket state = none
  -> first accept attempt opens a pending H5 ticket and refuses
  -> no silent acceptance
```

The gate is deliberately minimal. It does not pretend to judge scientific
truth; it prevents a working note from silently becoming a formal claim.

## Artifact lifecycle

```text
working artifact -> draft; cannot be promoted to accepted
formal artifact  -> can be promoted
```

If source claims are linked, every source claim must already be `formal`.

## API

```text
POST /api/claims/<id>/scope
GET  /api/claims/<id>/formal-gate
POST /api/artifacts/<id>/scope
POST /api/artifacts/<id>/promote   (requires formal scope)
```

## CLI

```powershell
python scripts/artifact.py set-scope --id art_... --scope formal --apply
```

## What is still missing

```text
H5 automatic trigger
publication/export gate
formal sign-off artifact
```

This PR only closes the hard boundary:

```text
working cannot be accepted
```
