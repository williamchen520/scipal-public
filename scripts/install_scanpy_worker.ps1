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
$mode = ""
try {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`" -EnvFile `"$EnvFile`""
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    $settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    $mode = "scheduledtask"
} catch {
    Write-Warning "Scheduled Task cmdlets unavailable; trying schtasks.exe"
    schtasks.exe /Create /SC ONLOGON /TN $TaskName /TR $command /F | Out-Null
    if ($LASTEXITCODE -eq 0) {
        $mode = "schtasks"
    } else {
        Write-Warning "schtasks.exe failed (exit $LASTEXITCODE); falling back to HKCU Run"
        $run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
        New-Item -Path $run -Force | Out-Null
        Set-ItemProperty -Path $run -Name $TaskName -Value $command
        $mode = "run"
    }
}
if ($Start) {
    if ($mode -eq "scheduledtask") {
        Start-ScheduledTask -TaskName $TaskName
    } elseif ($mode -eq "schtasks") {
        schtasks.exe /Run /TN $TaskName | Out-Null
    } else {
        Start-Process powershell.exe -WindowStyle Hidden -ArgumentList "-NoProfile","-ExecutionPolicy","Bypass","-File",$script,"-EnvFile",$EnvFile
    }
}
Write-Host "installed $TaskName ($mode)"
