param(
    [string]$IsccPath = "iscc.exe",
    [string]$IssPath = "deploy\desktop\scipalremote.iss",
    [switch]$DryRun,
    [switch]$RequireSignature
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$iss = Join-Path $root $IssPath
$exe = Join-Path $root "dist-desktop\SciPalRemote\SciPalRemote.exe"

if (-not (Test-Path -LiteralPath $iss)) {
    throw "Inno Setup script not found: $iss"
}
if (-not (Test-Path -LiteralPath $exe)) {
    throw "Build SciPalRemote.exe first: $exe"
}

if ($RequireSignature) {
    $signature = Get-AuthenticodeSignature -LiteralPath $exe
    if ($signature.Status -ne "Valid") {
        throw "SciPalRemote.exe is not Authenticode-signed: $($signature.Status)"
    }
}

$command = "$IsccPath `"$iss`""
if ($DryRun) {
    Write-Output $command
    exit 0
}

if (-not (Get-Command $IsccPath -ErrorAction SilentlyContinue)) {
    throw "iscc not found. Install Inno Setup or pass -IsccPath."
}
& $IsccPath $iss
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup failed with exit code $LASTEXITCODE"
}
$installer = Join-Path $root "dist-desktop\SciPalRemoteSetup.exe"
if (-not (Test-Path -LiteralPath $installer)) {
    throw "Installer was not produced: $installer"
}
if ($RequireSignature) {
    $installerSignature = Get-AuthenticodeSignature -LiteralPath $installer
    if ($installerSignature.Status -ne "Valid") {
        throw "SciPalRemoteSetup.exe is not Authenticode-signed: $($installerSignature.Status)"
    }
}
$digest = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath "$installer.sha256" -Value "$digest  SciPalRemoteSetup.exe" -Encoding ASCII
Write-Output "SCIPAL_DESKTOP installer=dist-desktop\\SciPalRemoteSetup.exe"
Write-Output "SCIPAL_DESKTOP installer_sha256=$digest"
