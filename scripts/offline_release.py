"""E13 offline bundle verification, upgrade/rollback planning and env fingerprint."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


class OfflineReleaseError(ValueError):
    def __init__(self, message: str, code: str = "offline_release_error") -> None:
        super().__init__(message)
        self.code = code


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(bundle_dir: str | Path) -> dict[str, Any]:
    root = Path(bundle_dir)
    target = root / "manifest.json"
    if not target.is_file():
        raise OfflineReleaseError("bundle manifest is missing", "manifest_missing")
    try:
        value = json.loads(target.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise OfflineReleaseError("bundle manifest is invalid JSON", "manifest_invalid") from exc
    if not isinstance(value, dict) or not isinstance(value.get("items"), list):
        raise OfflineReleaseError("bundle manifest shape is invalid", "manifest_invalid")
    return value


def verify_bundle(bundle_dir: str | Path) -> dict[str, Any]:
    root = Path(bundle_dir)
    manifest = load_manifest(root)
    errors: list[str] = []
    checked = 0
    for item in manifest.get("items") or []:
        if not isinstance(item, dict):
            errors.append("manifest item is not an object")
            continue
        raw = str(item.get("path") or "")
        candidate = (root / raw).resolve()
        try:
            candidate.relative_to(root.resolve())
        except ValueError:
            errors.append(f"unsafe manifest path: {raw}")
            continue
        if not raw or not candidate.is_file():
            errors.append(f"missing bundle file: {raw}")
            continue
        if int(item.get("size") or 0) != candidate.stat().st_size:
            errors.append(f"size mismatch: {raw}")
        if str(item.get("sha256") or "") != _sha256(candidate):
            errors.append(f"sha256 mismatch: {raw}")
        checked += 1
    if not (root / "install.sh").is_file():
        errors.append("install.sh is missing")
    return {"ok": not errors, "checked_files": checked, "errors": errors}


def air_gap_report(bundle_dir: str | Path) -> dict[str, Any]:
    root = Path(bundle_dir)
    manifest = load_manifest(root)
    install = root / "install.sh"
    text = install.read_text(encoding="utf-8", errors="replace") if install.is_file() else ""
    network_commands = sorted(set(re.findall(r"\b(?:curl|wget|pip\s+install|npm\s+install|git\s+clone)\b", text)))
    images_dir = root / "images"
    images = sorted(path.name for path in images_dir.glob("*.tar")) if images_dir.is_dir() else []
    return {
        "ok": not network_commands,
        "network_commands": network_commands,
        "images": images,
        "has_images": bool(images),
        "manifest_images": list(manifest.get("images") or []),
    }


def _version(value: str) -> tuple[int, int, int]:
    match = SEMVER_RE.fullmatch(str(value or "").strip())
    if not match:
        raise OfflineReleaseError(f"invalid version: {value!r}", "invalid_version")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def _migration_ids(values: Iterable[str]) -> list[str]:
    return sorted({str(item) for item in values if str(item).strip()})


def plan_upgrade(
    current_version: str,
    target_version: str,
    *,
    current_migrations: Iterable[str] = (),
    target_migrations: Iterable[str] = (),
    backup_path: str = "",
) -> dict[str, Any]:
    current = _version(current_version)
    target = _version(target_version)
    if target <= current:
        raise OfflineReleaseError("target version must be newer than current", "invalid_upgrade_target")
    old_migrations = set(_migration_ids(current_migrations))
    new_migrations = [item for item in _migration_ids(target_migrations) if item not in old_migrations]
    rollback = (
        plan_rollback(
            target_version=str(target_version), previous_version=str(current_version),
            backup_path=str(backup_path or ""),
        )
        if str(backup_path or "").strip()
        else {
            "kind": "offline_rollback_plan",
            "from_version": str(target_version),
            "to_version": str(current_version),
            "backup_path": "",
            "backup_required": True,
            "steps": [
                "stop_application",
                "restore_database_backup",
                "restore_previous_application_bundle",
                "verify_previous_version",
                "start_application",
                "run_smoke_checks",
            ],
        }
    )
    return {
        "kind": "offline_upgrade_plan",
        "current_version": str(current_version),
        "target_version": str(target_version),
        "migrations": new_migrations,
        "backup_required": True,
        "backup_path": str(backup_path or ""),
        "steps": [
            "verify_bundle",
            "take_database_backup",
            "stop_application",
            "apply_migrations",
            "start_application",
            "run_smoke_checks",
        ],
        "rollback": rollback,
    }


def plan_rollback(
    *,
    target_version: str,
    previous_version: str,
    backup_path: str = "",
) -> dict[str, Any]:
    if not str(backup_path or "").strip():
        raise OfflineReleaseError("rollback requires a database backup path", "backup_required")
    return {
        "kind": "offline_rollback_plan",
        "from_version": str(target_version),
        "to_version": str(previous_version),
        "backup_path": str(backup_path),
        "steps": [
            "stop_application",
            "restore_database_backup",
            "restore_previous_application_bundle",
            "verify_previous_version",
            "start_application",
            "run_smoke_checks",
        ],
    }


def environment_fingerprint(env_path: str | Path) -> dict[str, Any]:
    """Record environment key differences without exposing values."""
    target = Path(env_path)
    if not target.is_file():
        raise OfflineReleaseError("environment file is not found", "env_missing")
    keys = []
    nonempty = []
    for line in target.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        keys.append(key.strip())
        if value.strip():
            nonempty.append(key.strip())
    normalized = "\n".join(sorted(
        line.strip() for line in target.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#") and "=" in line
    ))
    return {
        "file": str(target),
        "keys": sorted(set(keys)),
        "nonempty_keys": sorted(set(nonempty)),
        "fingerprint": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="E13 offline release helper")
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--bundle-dir", required=True)
    air = sub.add_parser("air-gap")
    air.add_argument("--bundle-dir", required=True)
    upgrade = sub.add_parser("plan-upgrade")
    upgrade.add_argument("--current", required=True)
    upgrade.add_argument("--target", required=True)
    upgrade.add_argument("--backup-path", default="")
    rollback = sub.add_parser("plan-rollback")
    rollback.add_argument("--from-version", required=True)
    rollback.add_argument("--to-version", required=True)
    rollback.add_argument("--backup-path", required=True)
    args = parser.parse_args()
    if args.command == "verify":
        result = verify_bundle(args.bundle_dir)
    elif args.command == "air-gap":
        result = air_gap_report(args.bundle_dir)
    elif args.command == "plan-upgrade":
        result = plan_upgrade(args.current, args.target, backup_path=args.backup_path)
    else:
        result = plan_rollback(
            target_version=args.from_version, previous_version=args.to_version,
            backup_path=args.backup_path,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
