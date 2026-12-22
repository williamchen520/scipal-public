# SciPal Desktop Update Policy

> Date: 2026-12-22  
> Scope: `SciPalRemote` portable desktop client  
> Status: policy defined; unsigned installer built; signing certificate still required

## Current policy

```text
channel: stable
update mode: manual-verified-portable
auto-update: not implemented
silent executable download: forbidden
```

Users update by downloading a release zip, verifying its checksum and
Authenticode status, then running `scripts/install_desktop.ps1` against the new
zip. The existing URL configuration is preserved; the user must re-run the
installer explicitly.

Before downloading an update, the update policy gate can compare a release
manifest with the installed version:

```powershell
python scripts\check_desktop_update.py `
  --current-version 0.1.0 `
  --manifest dist-desktop\release.json
```

The gate rejects a different channel, a non-newer version, and an unsigned
target by default. It never downloads or executes an installer.

## Release manifest

`scripts/check_desktop_release.py --output release.json` emits the release
manifest. Required fields:

```text
schema_version
name
version
channel
min_supported_version
zip_sha256
exe_sha256
signed
signature_status
signature_required
update_policy
```

`--require-signature` is the publication gate. A release with
`signature_status=NotSigned` may be used for local POC testing but must not be
published as a stable update.

## Cadence

```text
stable feature release: quarterly
security / critical fix: as needed
hotfix: only after signed artifact and explicit human approval
```

No automatic release channel is enabled.

## Update procedure

```text
1. publish new zip, zip.sha256, release manifest and release notes
2. verify zip_sha256 matches the downloaded artifact
3. verify Authenticode status is Valid
4. install to the existing installation root with install_desktop.ps1
5. verify `SciPalRemote.exe --version`
6. keep the previous zip and manifest for manual rollback
7. record the release in the project release log
```

## Rollback

```text
keep the previous stable zip and manifest
rollback = rerun install_desktop.ps1 with the previous zip
no automatic rollback until an installer/update service is implemented
```

## Blockers before a public update channel

```text
no Authenticode signing certificate yet
unsigned Inno Setup installer built locally; signed installer still required
no auto-update service yet
clean Windows profile and previous-version upgrade tests still required
```

The update policy is deliberately conservative: SciPal does not silently
replace a user's installed executable.
