# Run the durable Scanpy worker with deployment env. Used by Scheduled Task.
param([string]$EnvFile = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $EnvFile) { $EnvFile = Join-Path $root "deploy\.env" }
$python = Join-Path $root "venv_sciPal_py312\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -and -not $_.StartsWith("#") -and $_.Contains("=")) {
            $k, $v = $_.Split("=", 2)
            if (-not [Environment]::GetEnvironmentVariable($k.Trim(), "Process")) {
                [Environment]::SetEnvironmentVariable($k.Trim(), $v.Trim(), "Process")
            }
        }
    }
}
$env:PYTHONUTF8 = "1"
$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
& $python (Join-Path $root "scripts\run_scanpy_worker.py") --poll 2 *>> (Join-Path $logDir "scanpy_worker.log")
