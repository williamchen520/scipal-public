# Push branches to GitHub (main) and Gitee (mirror)
# Usage: powershell -ExecutionPolicy Bypass -File scripts/push_all.ps1

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$defaults = @{
    github = "https://github.com/williamchen520/sci-pal.git"
    origin = "https://gitee.com/williamsucas/sci-pal.git"
}

function Ensure-Remote {
    param(
        [string]$Name,
        [string]$Url
    )
    $existing = & git -C $repo remote get-url $Name 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $existing) {
        Write-Host "==> adding remote $Name -> $Url"
        & git -C $repo remote add $Name $Url
        if ($LASTEXITCODE -ne 0) { throw "failed to add remote $Name" }
    }
}

function Invoke-GitWithRetry {
    param(
        [string[]]$GitArgs,
        [string]$Label,
        [int]$Attempts = 3
    )
    for ($i = 1; $i -le $Attempts; $i++) {
        & git -C $repo @GitArgs
        if ($LASTEXITCODE -eq 0) { return }
        if ($i -lt $Attempts) {
            $wait = 5 * $i
            Write-Warning "$Label failed (attempt $i/$Attempts); retry in ${wait}s"
            Start-Sleep -Seconds $wait
        }
    }
    throw "$Label failed after $Attempts attempts"
}

Ensure-Remote -Name "github" -Url $defaults.github
Ensure-Remote -Name "origin" -Url $defaults.origin

Write-Host "==> fetch GitHub"
Invoke-GitWithRetry -GitArgs @("fetch", "github") -Label "fetch github"

Write-Host "==> GitHub: DSH-dev mirror of dev"
Invoke-GitWithRetry -GitArgs @("push", "github", "github/dev:DSH-dev") -Label "push github DSH-dev"

Write-Host "==> Gitee mirror: dev / master / DSH-dev (all follow GitHub dev)"
Invoke-GitWithRetry -GitArgs @(
    "push", "origin",
    "github/dev:dev", "github/dev:master", "github/dev:DSH-dev"
) -Label "push gitee mirror"

Write-Host "done"
