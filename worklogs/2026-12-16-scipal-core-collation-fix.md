# Worklog: scipal_core collation version fix

> Date: 2026-12-16
> Branch: `chore/scipal-core-collation-fix`
> Scope: local `scipal_core` only, first validation step.

## What was done

- Stopped `deploy-app-1` and `deploy-watch-cron-1`.
- Dumped `scipal_core` to `G:\sciPal_deploy\backups\scipal_core_pre_reindex_20261216-211736.dump`.
- Ran `REINDEX DATABASE scipal_core;`.
- Ran `ALTER DATABASE scipal_core REFRESH COLLATION VERSION;`.
- Restarted both containers.

## Evidence

```text
backup size: 6,400,698 bytes
backup sha256: e8eceb09d735297f38dca1c6dfed55d63fa2d477f785adfd129fb868341e5edb
pg_restore entries: 1083
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
scipal_core | 2.36
```

- No collation warning on a fresh `scipal_core` connection.
- Health endpoint returned HTTP 200 (`status=ok`).
- `deploy-app-1`: healthy; `deploy-watch-cron-1`: up.

## Notes

- The collation fix followed the PostgreSQL hint: rebuild indexes before refreshing the stored version, rather than only updating metadata.
- Other databases remain at 2.41 by design for this first step; `scipal_rebuild` should be scheduled separately due to its ~6 GB size.
- The running container reports application version V33.96 while the repository is V33.97; this deployment image may lag the repo and is noted separately.
