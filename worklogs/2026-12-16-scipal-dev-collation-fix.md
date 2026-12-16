# Worklog: scipal_dev collation version fix

> Date: 2026-12-16
> Branch: `chore/scipal-core-collation-fix` (follow-up to scipal_core fix)

## What was done

- Confirmed `scipal_dev` had 0 active connections; did not stop app containers.
- Dumped `scipal_dev` to `G:\sciPal_deploy\backups\scipal_dev_pre_reindex_20261216-212046.dump`.
- Ran `REINDEX DATABASE scipal_dev;`.
- Ran `ALTER DATABASE scipal_dev REFRESH COLLATION VERSION;`.
- Verified `datcollversion = 2.36` and no warning on a fresh connection.

## Evidence

```text
backup size: 215,047 bytes
backup sha256: 9cbf52bb9081ba25da85f34bce37d5cf3ce34a02ff33a9576e5fc083db4c1d1f
pg_restore entries: 571
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
scipal_dev | 2.36
```

`deploy-app-1` remained healthy; `deploy-watch-cron-1` remained up.

## Next

Next active candidates: `scipal_code`, `scipal_docs`, `scipal_artifacts`, `scipal_trace`; `scipal_rebuild` (about 6 GB) should be scheduled separately. `scipal_tool_docs` already records 2.36.
