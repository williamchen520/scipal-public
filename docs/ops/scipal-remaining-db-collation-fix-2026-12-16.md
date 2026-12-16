# Remaining database collation cleanup (2026-12-16)

> Scope: system/legacy/test/staging databases on `scipal-pg`.
> Status: all non-template databases now record collation version 2.36.

## 1. Execution

Each database had 0 active connections at maintenance time; app containers were not stopped. For each database:

```sql
SET max_parallel_maintenance_workers = 0;
SET maintenance_work_mem = '256MB';
REINDEX DATABASE "<db>";
ALTER DATABASE "<db>" REFRESH COLLATION VERSION;
```

## 2. Backups

All custom-format dumps are in `G:\sciPal_deploy\backups\` with `.sha256` sidecars:

| Database | Backup file | Bytes | SHA-256 |
|---|---|---:|---|
| postgres | `postgres_pre_reindex_20261216-221132.dump` | 1,080 | `8c0fcc1655a9f978f698e925724e2dd5e0f3e87e2d7d4ed52480dfbfb1c20b2e` |
| template1 | `template1_pre_reindex_20261216-221135.dump` | 1,577 | `13772e21ce55e8c764bc1ce5cf7848997f66b89de32acc9bb1812d465473a317` |
| scipal_v2 | `scipal_v2_pre_reindex_20261216-221138.dump` | 124,569,104 | `b42d7ddc59a7575d92e667a121f540716cd6d4cba19304167701d29142855111` |
| scipal_core_stream | `scipal_core_stream_pre_reindex_20261216-221503.dump` | 4,146,161 | `9f4d0d5ec3eaab33e59033dfd6de8fc844d939cc6f428e5abb38729947a2855a` |
| scipal_dualwrite_soak | `scipal_dualwrite_soak_pre_reindex_20261216-221511.dump` | 2,859,236 | `714bfe11fc18d2dc76cb6171b56286c450e2f7187a21e24ab6e842c0ca5f2851` |
| scipal_staging_core | `scipal_staging_core_pre_reindex_20261216-221519.dump` | 241,568 | `4a1ef10800641aff99293d4fde79d2f59eb57bc123751ddf0d13a97eb33ff0b3` |
| scipal_staging_rebuild | `scipal_staging_rebuild_pre_reindex_20261216-221527.dump` | 140,657 | `cc740ce8aba31d604b8e704e228bc1d152065163c9c2060e94fc93746acdb4d8` |
| scipal_staging_code | `scipal_staging_code_pre_reindex_20261216-221534.dump` | 37,944 | `ae538dc92b10676f8ffd634a6e59dde5133507404607c4a329247a7be0864b52` |
| scipal_tenant_tenant-e2-demo | `scipal_tenant_tenant-e2-demo_pre_reindex_20261216-221537.dump` | 1,587 | `c7c2425293aa0475e54863bde2cacbbd3d4fe446c9627fbcec7316f4d285533a` |

## 3. Verification

```text
postgres | 2.36
template1 | 2.36
scipal_v2 | 2.36
scipal_core_stream | 2.36
scipal_dualwrite_soak | 2.36
scipal_staging_core | 2.36
scipal_staging_rebuild | 2.36
scipal_staging_code | 2.36
scipal_tenant_tenant-e2-demo | 2.36
```

The tenant demo database name contains hyphens and first failed with an unquoted identifier; retried successfully with a quoted identifier.

A final query for non-template databases with `datcollversion` distinct from 2.36 returned no rows.

App containers remained healthy (`deploy-app-1`) and up (`deploy-watch-cron-1`).
