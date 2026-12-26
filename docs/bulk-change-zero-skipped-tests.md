# Bulk change: environment-gate skipped tests

[BULK_CHANGE_APPROVED]

## Approval

Human approved the authorization plan gate G3 and continued through the
remaining skipped-test cleanup.

## Scope

Replace environment-dependent `unittest.skipUnless` decorators with explicit
`env_gated` discovery gating, remove four obsolete tests, and document how to
run environment-gated tests.
