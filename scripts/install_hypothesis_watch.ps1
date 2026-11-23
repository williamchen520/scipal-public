# Register the S9 hypothesis watch loop as a per-user Scheduled Task.
param(
    [string]$TaskName = "SciPalHypothesisWatch",
    [string]$EnvFile = "G:\sciPal_deploy\deploy\.env",
    [int]$Interval = 3600,
    [switch]$Start
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $root "scripts\run_hypothesis_watch.ps1"
$command = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runner`" -EnvFile `"$EnvFile`" -Interval $Interval"
$registered = $false

try {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runner`" -EnvFile `"$EnvFile`" -Interval $Interval"
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    $settings = New-ScheduledTaskSettingsSet `
        -RestartCount 999 `
        -RestartInterval (New-TimeSpan -Minutes 5) `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable `
        -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    $registered = $true
} catch {
    Write-Warning "Scheduled Task unavailable; falling back to HKCU Run"
    $run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    New-Item -Path $run -Force | Out-Null
    Set-ItemProperty -Path $run -Name $TaskName -Value $command
}

if ($Start) {
    if ($registered) {
        Start-ScheduledTask -TaskName $TaskName
    } else {
        Start-Process powershell.exe -WindowStyle Hidden -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $runner, "-EnvFile", $EnvFile, "-Interval", $Interval
    }
}

if ($registered) {
    Write-Host "installed scheduled task $TaskName"
    Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName, State
} else {
    Write-Host "installed HKCU Run entry $TaskName (Scheduled Task unavailable)"
}
