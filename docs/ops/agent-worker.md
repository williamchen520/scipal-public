# Agent Worker Daemon

## Install

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install_agent_worker.ps1 -Start
```

Installs a per-user Scheduled Task `SciPalAgentWorker`:

- starts at logon
- restarts up to 999 times at 1-minute intervals if it exits
- single instance via `logs/agent_worker.lock`

## Check

```powershell
Get-ScheduledTask -TaskName SciPalAgentWorker
Get-Content logs/agent_worker.log -Tail 20
Get-Content logs/agent_worker.heartbeat
```

## Remove

```powershell
powershell -ExecutionPolicy Bypass -File scripts/uninstall_agent_worker.ps1
```

## Notes

The worker runs on the host, not in Docker, so `code_rag` tasks can use the
host Docker client. It reads deployment env from
`G:\sciPal_deploy\deploy\.env` by default.
