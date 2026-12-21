param(
    [string]$ZipPath = "dist-desktop\SciPalRemote.zip",
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA "SciPal"),
    [switch]$NoShortcut,
    [switch]$DesktopShortcut
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $ZipPath)) {
    throw "Zip not found: $ZipPath"
}
$resolved = (Resolve-Path -LiteralPath $ZipPath).Path
New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
Expand-Archive -Path $resolved -DestinationPath $InstallRoot -Force
$exe = Join-Path $InstallRoot "SciPalRemote\SciPalRemote.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "SciPalRemote.exe not found after extraction: $exe"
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
