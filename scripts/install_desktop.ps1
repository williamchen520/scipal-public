param(
    [string]$ZipPath = "dist-desktop\SciPalRemote.zip",
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA "SciPal"),
    [switch]$NoShortcut,
    [switch]$DesktopShortcut,
    [switch]$RequireSignature,
    [switch]$SkipChecksum
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $ZipPath)) {
    throw "Zip not found: $ZipPath"
}
$resolved = (Resolve-Path -LiteralPath $ZipPath).Path
if (-not $SkipChecksum) {
    $checksumPath = "$resolved.sha256"
    if (-not (Test-Path -LiteralPath $checksumPath)) {
        throw "Checksum not found: $checksumPath"
    }
    $expected = ((Get-Content -LiteralPath $checksumPath -TotalCount 1) -split '\s+')[0].ToLowerInvariant()
    $actual = (Get-FileHash -LiteralPath $resolved -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($expected -ne $actual) {
        throw "Zip checksum mismatch"
    }
}
New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
Expand-Archive -Path $resolved -DestinationPath $InstallRoot -Force
$exe = Join-Path $InstallRoot "SciPalRemote\SciPalRemote.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "SciPalRemote.exe not found after extraction: $exe"
}
if ($RequireSignature) {
    $signature = Get-AuthenticodeSignature -LiteralPath $exe
    if ($signature.Status -ne "Valid") {
        throw "SciPalRemote.exe is not Authenticode-signed: $($signature.Status)"
    }
}
if (-not $NoShortcut) {
    $shell = New-Object -ComObject WScript.Shell
    $startMenu = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"
    New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
    $shortcut = $shell.CreateShortcut((Join-Path $startMenu "SciPal.lnk"))
    $shortcut.TargetPath = $exe
    $shortcut.WorkingDirectory = Split-Path $exe
    $shortcut.Description = "SciPal Remote Desktop"
    $shortcut.Save()
    if ($DesktopShortcut) {
        $desktop = [Environment]::GetFolderPath("Desktop")
        $desktopShortcut = $shell.CreateShortcut((Join-Path $desktop "SciPal.lnk"))
        $desktopShortcut.TargetPath = $exe
        $desktopShortcut.WorkingDirectory = Split-Path $exe
        $desktopShortcut.Description = "SciPal Remote Desktop"
        $desktopShortcut.Save()
    }
}
Write-Output "SCIPAL_DESKTOP installed=$exe"
