# Worklog: scipal_code collation version fix

> Date: 2026-12-16
> Branch: `chore/scipal-core-collation-fix`

## What was done

- Confirmed `scipal_code` had 0 active connections; left app containers and code API process running.
- Backed up `scipal_code` to `G:\sciPal_deploy\backups\scipal_code_pre_reindex_20261216-212415.dump`.
- Ran `REINDEX DATABASE scipal_code;`.
- Ran `ALTER DATABASE scipal_code REFRESH COLLATION VERSION;`.
- Verified `datcollversion = 2.36` and no warning on a fresh connection.

## Evidence

```text
backup size: 48,639,125 bytes
backup sha256: 35caa545dc589ca15e8bd0ad24e613aee501cd2ff89514763e4475bf3905a8f9
pg_restore entries: 125
REINDEX
ALTER DATABASE
NOTICE: changing version from 2.41 to 2.36
scipal_code | 2.36
```

## Separate issue

`code_rag.api` on port 5010 was already returning 500 on `/health` before this maintenance and still did afterwards. This is tracked separately from the collation fix; the database collation warning for `scipal_code` is gone.
