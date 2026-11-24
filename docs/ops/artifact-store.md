# Artifact Payload Store

## Database

```text
scipal_artifacts
  public.artifact_payloads
```

No cross-database foreign keys. `scipal_core.artifact_manifest` points here via:

```text
storage_ref = artifact://<artifact_id>
```

## Schema

```sql
artifact_payloads(
  artifact_id text primary key,
  content bytea not null,
  media_type text not null,
  size_bytes integer not null,
  sha256 text not null,
  created_at timestamptz not null
)
```

Payloads are immutable:

```text
same artifact_id + same sha256 -> idempotent
same artifact_id + different sha256 -> error
```

## DSN

```text
SCIPAL_ARTIFACTS_DSN
SCIPAL_ARTIFACTS_READER_DSN
```

Use a dedicated login, not the PostgreSQL superuser.

## Apply schema

```powershell
Get-Content deploy/artifacts/001_artifact_payloads.sql |
  docker exec -i scipal-pg psql -U scipal -d scipal_artifacts -v ON_ERROR_STOP=1
```

## Smoke

```powershell
python scripts/artifact.py create `
  --class code --content 'print(1)' `
  --mode classified --store --apply

python scripts/artifact.py fetch --id art_...
```

Expected:

```text
manifest.storage_ref = artifact://art_...
artifact_payloads.sha256 matches manifest.content_hash
```

## Boundary

```text
manifest: scipal_core
payload:  scipal_artifacts
index:    derived / separate
no federation index
```
