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

## Larger-scale drill

```text
rows per table: 100,000
total rows:     300,000
backup time:    3.95 s
restore time:   3.82 s
encrypted dump: 1,437,136 bytes
backup sha256:  5c007bcd878915f006abf800bac6e7cf7d910fa88b17cc2299d0ca1876952f25
restore exit:   0
verify.ok:      true
```

The timings exclude container startup and package installation. All three
table digests matched after restore:

```text
public.audit_events   3dde1f8ba288d98ceb8986c0525c3e4e2291af9585c4ff0fd7d87cbed1ec7bc2
public.rag_evidence   d60954668476becfafcd2734c465084b06263d5cc2d89aa64f16bc916a425383
public.evidence_rows  f1c51688222a6e2db1a488c1e815532ac58be67d951c031ce38230f9e9f83ef1
```

## 1M rows/table drill

```text
rows per table:        1,000,000
total rows:            3,000,000
backup time:           28.58 s
restore time:          28.91 s
encrypted dump:        14,735,504 bytes
backup sha256:         c2af39cea609ede703854e68a37af369c5afe4e4df3ab78daf24b23950bc8b26
restore exit:          0
verify.ok:             true
```

All three table digests matched:

```text
public.audit_events   54b30c5689d77ce4266f703f338c86fc0c530736f716af19c035b4746a4daabf
public.rag_evidence   969fcb424fb02118e680507b983b15ef0a6c45d03e99d3b1bef89a4fafec3197
public.evidence_rows  04df4c4d301930569ae1cae18f203b3ce771039db6cdb88c44abbe05d6b86a28
```

## Concurrent restore drill

```text
rows per table:        50,000
total rows:            150,000
backup time:           5.37 s
targets:               scipal_dst_a + scipal_dst_b
restore concurrency:   2
wall-clock:            22.52 s (includes PowerShell job startup overhead)
target A exit:         0, verify.ok=true
target B exit:         0, verify.ok=true
```

Both independent targets matched all three source table digests:

```text
public.audit_events   28110c28840910cbc38a8a1845abab3ec7a1b5b5bf346e2e463f93ea458eeb5a
public.rag_evidence   33cf4603d893d0e4660859e31ac145779cb79af8a0f89492a80aec308964a0cd
public.evidence_rows  6395fc97ec92d06c7886a0af3174f8b5d54999804ade0af59e8d291b0a0c9c75
```

## Failure found and fixed

The first attempt used a PostgreSQL 17 client against the PostgreSQL 16 server.
`pg_restore` failed with:

```text
ERROR: unrecognized configuration parameter "transaction_timeout"
```

The restore then succeeded with the PostgreSQL 16 client. Operational rule:
keep `pg_dump`/`pg_restore` major version aligned with the server.
`scripts/personal_backup.py` now performs this check before backup/restore and
refuses a mismatched client/server major with a clear error.

## Boundary

```text
This drill used synthetic tables (1,000,000 rows per table in the largest run,
50,000 rows per table for the concurrent two-target run), not the full
production database.
It validates the Personal backup/restore script, encryption, manifest hashes,
config archive and evidence/audit digest check, not full-dataset or concurrent
production workload timing.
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
