# Schema Parity Guard

## Why

`SCIPAL_TENANT_PILOT` routes claim writes to `lib_ws_default`. A migration that
only changes `public` creates a real write failure:

```text
public.claim_card_evidence      has corpus_snapshot_id
lib_ws_default.claim_card_evidence  missing corpus_snapshot_id
-> add_evidence UndefinedColumn
```

v0.1.5 fixed that instance with `064_tenant_claims_snapshot.sql`. This guard
prevents the next one from being discovered by a user.

## Run

```powershell
python scripts/check_schema_parity.py
```

Default:

```text
public vs lib_ws_default
table prefix: claim_
tenant-only allowed: workspace_id
```

Exit codes:

```text
0  shared tables have the same columns (tenant workspace_id allowed)
1  drift found
2  DSN not configured
```

## Rules

```text
1. All claim_* migrations must update both schemas, or add an explicit adapter.
2. Tenant-only workspace_id is allowed; other extra columns are drift.
3. This is read-only; it never repairs a schema by itself.
```

Run it before a release and after any claim_* migration.
