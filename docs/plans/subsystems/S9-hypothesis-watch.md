# S9: Hypothesis Watch Loop

## Loop

```text
every interval
  -> select latest query per active hypothesis
  -> compute idempotency bucket
  -> POST /api/agent-tasks type=hypothesis_collect
  -> worker collects
  -> candidates status=proposed
  -> human review
```

This is the bridge from watch/cron to the existing durable task queue. It does
not create a second queue and does not accept candidates.

## Run once

```powershell
scripts\run_hypothesis_watch.ps1 -Interval 3600
```

or directly:

```powershell
python scripts/schedule_hypothesis_collect.py --once --limit 1
python scripts/schedule_hypothesis_collect.py --once --dry-run
```

## Loop

```powershell
python scripts/schedule_hypothesis_collect.py --loop --interval 3600
```

The idempotency key is:

```text
hypothesis_collect:<query_id>:<hour bucket>
```

So a retry in the same bucket returns the existing task instead of creating a
second collection.

## Selection rule

```text
hypotheses.lifecycle_status = active
latest hypothesis_queries row per hypothesis
limit controls how many hypotheses are considered
```

Old queries are not replayed. Add a new query to the hypothesis to change what
watch collects.

## Boundary

```text
watch schedules
worker collects
human reviews
human promotes
```

No automatic claim creation, no automatic acceptance.

## Windows Scheduled Task

Register at logon (does not start immediately):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File scripts\install_hypothesis_watch.ps1 `
  -EnvFile G:\sciPal_deploy\deploy\.env `
  -Interval 3600
```

Register and start immediately:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File scripts\install_hypothesis_watch.ps1 `
  -EnvFile G:\sciPal_deploy\deploy\.env `
  -Interval 3600 -Start
```

Check:

```powershell
Get-ScheduledTask -TaskName SciPalHypothesisWatch | Select TaskName,State
```

Remove:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File scripts\uninstall_hypothesis_watch.ps1
```

The task is per-user (`AtLogOn`), hidden, restarts up to 999 times, and uses
`MultipleInstances IgnoreNew`. If Scheduled Task registration is denied, the
installer falls back to an HKCU Run entry.
