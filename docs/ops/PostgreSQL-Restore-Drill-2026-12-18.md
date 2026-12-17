# PostgreSQL Restore Drill — 2026-12-18

> Status: passed
> Target: Personal Edition PostgreSQL-only backup/restore path
> Script: `scripts/personal_backup.py`

## Environment

```text
Docker: 29.9.2
PostgreSQL server: pgvector/pgvector:pg16
PostgreSQL client: postgres:16, pg_dump/pg_restore 16.16
Python: 3.12
psycopg: 3.2.6
openssl: 3.5.9
```

The host had no `pg_dump`/`pg_restore`/`psql`, so the drill ran inside
throwaway containers. The app container used the **PostgreSQL 16 client** to
match the 16 server.

## What was tested

```text
source DB: scipal_src
target DB: scipal_dst
tables seeded in source:
  public.audit_events   (2 rows)
  public.rag_evidence   (2 rows)
  public.evidence_rows  (1 row)

backup:
  pg_dump --format=custom --no-owner --no-acl
  openssl aes-256-cbc + pbkdf2 encryption
  config archive
  manifest with sha256 and table digests

restore:
  decrypt
  pg_restore --clean --if-exists --no-owner --no-acl
  config archive extraction
  verify_evidence_audit()
```

## Evidence

```text
backup manifest: /backups/drill16-20261217-200757_manifest.json
backup sha256:   df60738053a4cd5c9c7b27e35866319340a81ce58d639a6eaea2e3bee3ed9ad7
config sha256:   5ade873f8663b8d5bf745c1d9c6b87268e8a9f5780a4e52d032a4e7cd3bf0a74

restore exit: 0
verify.ok: true
```

Table digests matched:

```text
public.audit_events   2e85001728aeb28fb702ae59273b11896b5866d9ab365f95cb95e79c10040ba5
public.rag_evidence   92f081ddd519f303455b4325a1e93f720e86ecb0ee88ccf6da776d781358f25e
public.evidence_rows  f769cb6722cd8de0b11f145e5104c4b1a1c44667a5a31bfa779d503dd12592f1
```

## Failure found and fixed

The first attempt used a PostgreSQL 17 client against the PostgreSQL 16 server.
`pg_restore` failed with:

```text
ERROR: unrecognized configuration parameter "transaction_timeout"
```

The restore then succeeded with the PostgreSQL 16 client. Operational rule:
keep `pg_dump`/`pg_restore` major version aligned with the server.

## Boundary

```text
This drill used synthetic tables, not the full production database.
It validates the Personal backup/restore script, encryption, manifest hashes,
config archive and evidence/audit digest check, not production-scale timing.
```

## Reproduce (outline)

```text
1. start pgvector/pgvector:pg16 server container on an isolated Docker network
2. seed public.audit_events / public.rag_evidence / public.evidence_rows
3. create a second empty database as restore target
4. in a postgres:16 container with python3 + python3-psycopg:
     python3 scripts/personal_backup.py --dest-dir /backups --label drill16
5. restore with --manifest <manifest> --restore-config-dir /restored --force
6. require verify.ok == true
```

Clean up the throwaway containers/network and backup temp directory after the
drill. Do not reuse the drill passphrase for real backups.
