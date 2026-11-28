# Register the H5 daily digest as a per-user Scheduled Task.
param(
    [string]$TaskName = "SciPalH5Digest",
    [string]$EnvFile = "G:\sciPal_deploy\deploy\.env",
    [string]$Time = "09:00",
    [switch]$Start
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $root "scripts\run_h5_digest.ps1"
try {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runner`" -EnvFile `"$EnvFile`""
    $trigger = New-ScheduledTaskTrigger -Daily -At $Time
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    Write-Host "installed scheduled task $TaskName at $Time"
    Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName, State
    if ($Start) { Start-ScheduledTask -TaskName $TaskName }
} catch {
    Write-Warning "Scheduled Task unavailable: $($_.Exception.Message)"
    Write-Warning "Run manually: powershell -ExecutionPolicy Bypass -File `"$runner`""
    exit 1
}
