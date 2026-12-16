# `scipal_docs` / `scipal_artifacts` / `scipal_trace` collation fix (2026-12-16)

> Scope: three local active-support databases; container `scipal-pg` (PostgreSQL 16.16, glibc 2.36).
> Trigger: stored `datcollversion` 2.41 on a 2.36 container.

## 1. Preconditions

Each database had 0 active connections; app containers were not stopped.

| Database | Size | Indexes |
|---|---:|---:|
| `scipal_docs` | 61.8 MB | 9 |
| `scipal_artifacts` | 7.9 MB | 2 |
| `scipal_trace` | 8.0 MB | 3 |

## 2. Backups

```text
G:\sciPal_deploy\backups\scipal_docs_pre_reindex_20261216-212727.dump
  size: 16,590,744 bytes
  sha256: a735cf882b9eed5086fb42079e2c78449fa115149a27e85a2cb024c9bb47e003

G:\sciPal_deploy\backups\scipal_artifacts_pre_reindex_20261216-212742.dump
  size: 8,193 bytes
  sha256: df42e9d791bf80002ee6f638f2bf754359f0b70d95b13a4033f9371c07c303e0

G:\sciPal_deploy\backups\scipal_trace_pre_reindex_20261216-212745.dump
  size: 15,054 bytes
  sha256: 1d7198bac50e621602ec9946e2514788d23441c3f7304f71535f03af83759173
```

## 3. Commands

For each database:

```sql
REINDEX DATABASE <db>;
ALTER DATABASE <db> REFRESH COLLATION VERSION;
```

## 4. Verification

```text
scipal_docs       | 2.36
scipal_artifacts  | 2.36
scipal_trace      | 2.36
```

- Fresh connections no longer emit the collation warning.
- `deploy-app-1` remained healthy; `/api/health` returned HTTP 200.

## Remaining

- `scipal_rebuild` (about 6 GB, 115 indexes) still needs a separate maintenance window.
- `scipal_tool_docs` already records 2.36.
- Legacy/test/staging databases remain at 2.41 by choice.
