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

## Backup

`deploy/pg_backup.sh` now includes the separate `scipal_artifacts` database:

```text
SCIPAL_ARTIFACTS_DSN
SCIPAL_ARTIFACTS_BACKUP_INTERVAL_SECONDS  default 86400
SCIPAL_ARTIFACTS_BACKUP_RETENTION_SECONDS default 2592000 (30d)
```

It uses the same `pg_dump --format=custom` + `pg_restore --list` +
AES-256-CBC/PBKDF2 encryption as core/corpus.

Restore drill:

```bash
pg_restore --clean --if-exists -d scipal_artifacts artifact.dump
python scripts/artifact.py fetch --id art_...
```

## Ephemeral GC

```powershell
# dry-run
python scripts/gc_artifacts.py --days 7

# apply
python scripts/gc_artifacts.py --days 7 --apply
```

Only:

```text
storage_mode = ephemeral
state = draft
older than N days
```

are collected. Accepted/private/classified artifacts are never touched.
The manifest row remains, `storage_ref` is cleared, and an
`artifact_manifest_events` row `gc:ephemeral` is appended.

## Boundary

```text
payload bytes and backup stay in scipal_artifacts
manifest stays in scipal_core
GC never deletes accepted artifacts
```
