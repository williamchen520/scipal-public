# Run the hypothesis watch loop with deployment env. Used by a Scheduled Task.
param(
    [string]$EnvFile = "G:\sciPal_deploy\deploy\.env",
    [int]$Interval = 3600
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root "venv_sciPal_py312\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -and -not $_.StartsWith("#") -and $_.Contains("=")) {
            $k, $v = $_.Split("=", 2)
            if (-not [Environment]::GetEnvironmentVariable($k.Trim(), "Process")) {
                $value = $v.Trim().Replace("@host.docker.internal:5433", "@127.0.0.1:5433")
                [Environment]::SetEnvironmentVariable($k.Trim(), $value, "Process")
            }
        }
    }
}
$env:PYTHONUTF8 = "1"
$logDir = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "hypothesis_watch.log"
& $python (Join-Path $root "scripts\schedule_hypothesis_collect.py") --loop --interval $Interval *>> $log
