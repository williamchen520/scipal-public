# Scanpy Worker Install Smoke — 2026-12-18

> Status: fallback verified; Windows Task Scheduler unavailable in this environment

## What was run

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install_scanpy_worker.ps1 `
  -TaskName SciPalScanpyWorkerSmoke -EnvFile <temp env>
```

The installer attempted to register a per-user Scheduled Task and then reported:

```text
WARNING: Scheduled Task cmdlets unavailable; trying schtasks.exe
WARNING: schtasks.exe failed (exit 1); falling back to HKCU Run
installed SciPalScanpyWorkerSmoke
```

The `schtasks.exe` attempt returned `ERROR: Access is denied.` in this
environment.

## Fallback evidence

The HKCU Run value was written with the expected launcher and EnvFile:

```text
powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass
  -File "D:\sciPal\scripts\run_scanpy_worker.ps1"
  -EnvFile "C:\Users\...\Temp\scipal-scanpy-worker-smoke.env"
```

It was then removed:

```text
HKCU_RUN_REMOVED
```

## Boundary

```text
The HKCU Run fallback path was verified and cleaned up.
The cmdlet path and the schtasks.exe path were both unavailable/denied in this
environment; actual Task Scheduler validation remains open.
```

The smoke did not start the worker; it only validated installation/cleanup.
