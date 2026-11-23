# Remove the S9 hypothesis watch Scheduled Task / HKCU fallback.
param(
    [string]$TaskName = "SciPalHypothesisWatch"
)

$ErrorActionPreference = "Stop"
$removed = $false

try {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($task) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "removed scheduled task $TaskName"
        $removed = $true
    }
} catch {
    Write-Warning "Scheduled Task removal failed: $_"
}

$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
if (Get-ItemProperty -Path $run -Name $TaskName -ErrorAction SilentlyContinue) {
    Remove-ItemProperty -Path $run -Name $TaskName
    Write-Host "removed HKCU Run entry $TaskName"
    $removed = $true
}

if (-not $removed) {
    Write-Host "nothing registered for $TaskName"
}
