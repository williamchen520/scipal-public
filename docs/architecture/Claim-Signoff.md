# Claim Sign-off Artifact

A formal claim can emit an independent sign-off artifact from Claims.

## Payload

```text
kind: claim_signoff
claim_id / title / claim_text
scope / status / decision / decision_note
qualifiers / warrant
evidence ids + relations
formal_gate checks
signed_by: human
signed_at
```

## Behavior

```text
- only shown for scope=formal
- refuses when the formal gate is blocked
- creates a new working artifact_class=claim_signoff
- source_claim_ids=[claim_id]
- does not auto-promote to formal
```

Promotion remains a human action in Artifact Center.
