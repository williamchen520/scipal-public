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
pending / reviewing / disputed / rejected_rerun -> gate false
accepted_main / accepted_side / none -> allowed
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

## Publication/export gate

```text
GET /api/artifacts/<id>/export
```

Only passes when:

```text
scope = formal
state = accepted
storage_mode != ephemeral
content_hash present
payload exists and sha256 matches content_hash
source claims non-empty, exist, accepted, formal
source claim hashes match the hashes frozen at promote
```

Working artifacts remain downloadable as payload for inspection, but cannot
produce a formal citation record.

## Claims UI

`/claims.html` now shows:

```text
scope badge: working / formal
working banner: not for citation / not for external release
formal gate checklist
explicit "设为 formal" button
```

The button uses the human action token from the page session; DSH cannot
perform this action.

## Human-only formal writes

Formal scope / promotion / accept require:

```text
X-SCIPAL-Human-Action: <SCIPAL_HUMAN_ACTION_TOKEN>
```

The DSH MCP layer does not receive this token and cannot promote/publish.
Local CLI remains a human path. The guard fails closed if the env is missing.

## What is still missing

```text
H5 automatic trigger
formal sign-off artifact
```

This PR only closes the hard boundary:

```text
working cannot be accepted
```
