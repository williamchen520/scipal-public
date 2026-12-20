# Canonical JSON Evidence

SciPal separates canonical/signed evidence from queryable JSONB payloads.

## Canonical JSON

`services.runtime.canonical_json` provides the shared representation:

```python
from services.runtime.canonical_json import dumps, sha256_hex

text = dumps(value)          # sorted keys, compact separators, UTF-8
digest = sha256_hex(value)
```

Used by sandbox attestations and the audit hash chain so mapping order and
JSON whitespace do not change the digest.

## Sandbox attestation

`sign_result` now includes `payload_sha256` inside the attestation. It is the
SHA-256 of the canonical result payload. `verify_result` checks:

```text
HMAC signature
payload_sha256 (when present; legacy attestations remain verifiable)
```

When a signed result is stored on a candidate derivation,
`tests_json` keeps:

```text
attestation
canonical_json
canonical_sha256
```

The canonical JSON is stored as a string value inside JSONB, so it is not
reformatted by JSONB key ordering. It can be re-verified later.

## Audit chain

Audit hashes are computed from the application canonical event body before
JSONB insertion. A regression test verifies that mapping key reordering does
not change the hash.

## Policy snapshot identity

The Archify pilot summary and `code.architecture.checked` audit event include
the local policy file hash:

```text
policy_path
policy_sha256
```

The policy file remains the versioned Git JSON source of truth; the hash binds
a run to the exact policy content without storing a second editable copy.
