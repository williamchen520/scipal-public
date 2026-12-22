# SciPal Desktop Signing Schedule

> Date: 2026-12-23  
> Scope: `SciPalRemote.exe` and `SciPalRemoteSetup.exe`  
> Status: schedule defined; certificate not yet available

## Current state

```text
release artifact: dist-desktop/SciPalRemote.zip
exe:              dist-desktop/SciPalRemote/SciPalRemote.exe
Authenticode:     NotSigned
release gate:     scripts/check_desktop_release.py --require-signature
installer:        unsigned SciPalRemoteSetup.exe built with Inno Setup 6
installer gate:   scripts/build_desktop_installer.ps1 -RequireSignature
```

## Certificate plan

```text
type:          OV or EV code-signing certificate
owner:         SciPal release owner
storage:       hardware token or approved secret-manager-backed signing service
private key:   never in the repository or build artifacts
rotation:      annually or on compromise
revocation:    immediate, followed by release withdrawal and incident notes
```

The certificate is not present in this workspace. Do not create a self-signed
artifact and call it a public release. The unsigned installer is local-only.

## Signing schedule

```text
T-2 weeks  confirm certificate/token availability and signing owner
T-1 week   build signed candidate, verify checksum and Authenticode
T-3 days   clean Windows-profile install and previous-version upgrade tests
T-1 day    publish release manifest, notes and rollback zip
release    publish only after the signature gate passes
hotfix     same gate; no unsigned emergency release
```

## Signing procedure

```text
1. build SciPalRemote.exe
2. sign the exe with the approved certificate
3. build SciPalRemoteSetup.exe
4. sign the installer
5. run check_desktop_release.py --require-signature
6. verify the installer signature separately
7. record signer identity, timestamp and certificate fingerprint
8. publish zip, installer, checksum and release manifest
```

## Release gate

```text
unsigned exe:       must not be published as stable
unsigned installer: must not be published as stable
failed checksum:    must not be published
failed upgrade:     must not be published
missing rollback:   must not be published
```

The current POC artifact remains local-only until a certificate is provided.
