# SciPal Desktop Release Checklist

This checklist covers the thin remote PyWebView client. It is a portable POC
release; it is not a signed or auto-updating installer.

## Build

```powershell
cd web
npm run build
cd ..
python scripts/build_desktop.py --remote --zip
```

Expected artifacts:

```text
dist-desktop/SciPalRemote/SciPalRemote.exe
dist-desktop/SciPalRemote.zip
dist-desktop/SciPalRemote.zip.sha256
```

## Verify

```powershell
dist-desktop\SciPalRemote\SciPalRemote.exe --version
dist-desktop\SciPalRemote\SciPalRemote.exe --url https://scipal.example --print-url
Get-FileHash dist-desktop\SciPalRemote.zip -Algorithm SHA256

# release verification gate (currently reports NotSigned)
python scripts\check_desktop_release.py --artifact-dir dist-desktop
python scripts\check_desktop_release.py --artifact-dir dist-desktop --require-signature

# release manifest for the manual update policy
python scripts\check_desktop_release.py --artifact-dir dist-desktop --output dist-desktop\release.json
```

Update policy: [desktop-update-policy.md](desktop-update-policy.md).
Signing schedule: [desktop-signing-schedule.md](desktop-signing-schedule.md).

Manual checks:

```text
first-run Connect SciPal form opens without a saved config
valid URL is saved under the platform config directory
invalid URL shows an error
remote SciPal page loads and login works
close/reopen reuses the saved URL
```

## Install (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_desktop.ps1 `
  -ZipPath dist-desktop\SciPalRemote.zip `
  -InstallRoot "$env:LOCALAPPDATA\SciPal" `
  -RequireSignature
```

The script extracts to `%LOCALAPPDATA%\SciPal\SciPalRemote` and creates a
Start Menu shortcut. `-DesktopShortcut` also creates a desktop shortcut;
`-NoShortcut` skips shortcuts for CI or portable setups. The zip checksum is
verified by default; `-SkipChecksum` is only for local development.
`-RequireSignature` verifies the extracted executable's Authenticode status
and currently fails for the unsigned POC artifact.

## Release boundaries

```text
no Authenticode signing yet (requires a certificate)
no installer EXE/MSI yet
no auto-update yet
manual upgrade: run install_desktop.ps1 with the new zip
update policy: manual-verified-portable
never commit dist-desktop/ or build-desktop/
```

Before a public release:

```text
sign SciPalRemote.exe and the installer
verify the SHA-256 checksum
publish release notes and the remote URL requirement
test a clean Windows profile
test upgrade from the previous version
```

`scripts/check_desktop_release.py` verifies the zip checksum, exe presence,
and Authenticode signature status. `--require-signature` is a release gate and
will fail until a signing certificate is configured.

Installer build (Inno Setup):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_desktop_installer.ps1 -DryRun
powershell -ExecutionPolicy Bypass -File scripts\build_desktop_installer.ps1 -RequireSignature
```

The Inno Setup script is `deploy/desktop/scipalremote.iss`. An unsigned
`dist-desktop/SciPalRemoteSetup.exe` plus `.sha256` was built locally with
Inno Setup 6; the installer is not yet signed.

Validated on Windows on 2026-12-21:

```text
SciPalRemote.zip + .sha256 generated
install_desktop.ps1 extracted to a temp profile
installed SciPalRemote.exe --version: exit 0
```

Unsigned installer smoke on 2026-12-23:

```text
SciPalRemoteSetup.exe built and checksum generated
silent install exit 0
installed SciPalRemote.exe --version: SciPalRemote 0.1.0
installer and exe remain NotSigned
```
