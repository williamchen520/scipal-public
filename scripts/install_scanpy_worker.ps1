# Install the durable Scanpy worker as a per-user Scheduled Task.
param(
    [string]$TaskName = "SciPalScanpyWorker",
    [string]$EnvFile = "",
    [switch]$Start
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $EnvFile) { $EnvFile = Join-Path $root "deploy\.env" }
$script = Join-Path $root "scripts\run_scanpy_worker.ps1"
$command = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`" -EnvFile `"$EnvFile`""
$registered = $false
try {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`" -EnvFile `"$EnvFile`""
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    $settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    $registered = $true
} catch {
    Write-Warning "Scheduled Task unavailable; falling back to HKCU Run"
    $run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    New-Item -Path $run -Force | Out-Null
    Set-ItemProperty -Path $run -Name $TaskName -Value $command
}
if ($Start) {
    if ($registered) { Start-ScheduledTask -TaskName $TaskName }
    else { Start-Process powershell.exe -WindowStyle Hidden -ArgumentList "-NoProfile","-ExecutionPolicy","Bypass","-File",$script,"-EnvFile",$EnvFile }
}
Write-Host "installed $TaskName"
