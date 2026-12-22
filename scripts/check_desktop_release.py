#!/usr/bin/env python3
"""Verify a SciPal remote desktop release artifact and checksum.

The check is intentionally independent of build generation: it can be run on
an extracted or downloaded release directory before publishing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.desktop_config import APP_VERSION


class ReleaseCheckError(RuntimeError):
    def __init__(self, message: str, code: str = "release_check_error") -> None:
        super().__init__(message)
        self.code = code


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_checksum(zip_path: Path) -> str:
    checksum_path = Path(str(zip_path) + ".sha256")
    if not checksum_path.is_file():
        raise ReleaseCheckError(f"checksum missing: {checksum_path}", "checksum_missing")
    expected = checksum_path.read_text(encoding="utf-8").strip().split()[0]
    if len(expected) != 64:
        raise ReleaseCheckError("checksum file has invalid format", "checksum_invalid")
    actual = _sha256(zip_path)
    if actual != expected:
        raise ReleaseCheckError("zip checksum mismatch", "checksum_mismatch")
    return actual


def _windows_signature(exe: Path) -> dict[str, Any]:
    if os.name != "nt":
        return {"status": "unsupported", "valid": False}
    escaped = str(exe).replace("'", "''")
    script = (
        f"$s = Get-AuthenticodeSignature -LiteralPath '{escaped}'; "
        "$s.Status"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "error", "valid": False, "error": str(exc)}
    status = result.stdout.strip() or "unknown"
    return {"status": status, "valid": status.lower() == "valid"}


def verify_release(
    artifact_dir: str | Path,
    *,
    name: str = "SciPalRemote",
    channel: str = "stable",
    min_supported_version: str = "",
    require_signature: bool = False,
    signature_checker: Callable[[Path], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    root = Path(artifact_dir)
    zip_path = root / f"{name}.zip"
    exe_path = root / name / f"{name}.exe"
    if not zip_path.is_file():
        raise ReleaseCheckError(f"release zip missing: {zip_path}", "zip_missing")
    if not exe_path.is_file():
        raise ReleaseCheckError(f"release exe missing: {exe_path}", "exe_missing")
    zip_digest = verify_checksum(zip_path)
    checker = signature_checker or _windows_signature
    signature = dict(checker(exe_path) or {})
    signed = bool(signature.get("valid"))
    if require_signature and not signed:
        raise ReleaseCheckError(
            f"release is not Authenticode-signed: {signature.get('status', 'unknown')}",
            "signature_required",
        )
    return {
        "schema_version": 1,
        "name": name,
        "version": APP_VERSION,
        "channel": channel,
        "min_supported_version": min_supported_version,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "zip": str(zip_path),
        "exe": str(exe_path),
        "zip_sha256": zip_digest,
        "exe_sha256": _sha256(exe_path),
        "signed": signed,
        "signature_status": str(signature.get("status") or "unknown"),
        "signature_required": bool(require_signature),
        "update_policy": "manual-verified-portable",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", default=str(ROOT / "dist-desktop"))
    parser.add_argument("--name", default="SciPalRemote")
    parser.add_argument("--channel", default="stable")
    parser.add_argument("--min-supported-version", default="")
    parser.add_argument("--require-signature", action="store_true")
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)
    try:
        report = verify_release(
            args.artifact_dir, name=args.name,
            channel=args.channel,
            min_supported_version=args.min_supported_version,
            require_signature=args.require_signature,
        )
    except ReleaseCheckError as exc:
        print(f"ERROR {exc.code}: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
