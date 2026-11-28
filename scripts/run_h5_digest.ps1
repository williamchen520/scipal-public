# Run the H5 daily digest and write logs/h5_digest.md. Used by Scheduled Task.
param(
    [string]$EnvFile = "G:\sciPal_deploy\deploy\.env",
    [string]$OutFile = ""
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
if (-not $OutFile) { $OutFile = Join-Path $root "logs\h5_digest.md" }
$env:PYTHONUTF8 = "1"
& $python (Join-Path $root "scripts\arbitration_digest.py") --format md --out $OutFile
