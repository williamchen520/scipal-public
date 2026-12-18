"""P1.3: PostgreSQL + config backup/restore with audit/evidence verification.

SQLite is intentionally not used: Personal runtime is PostgreSQL-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_FILES = (
    ROOT / ".env.example",
    ROOT / "config" / "paths.py",
    ROOT / "config" / "settings.py",
    ROOT / "config" / "governance_gates.json",
    ROOT / "config" / "context_policy.json",
    ROOT / "deploy" / ".env.example",
)
TABLE_DIGEST_TABLES = (
    "public.audit_events",
    "public.rag_evidence",
    "public.evidence_rows",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run(command: list[str], *, env: Mapping[str, str] | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        command, text=True, capture_output=True,
        env={**os.environ, **dict(env or {})},
    )
    if proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {command[0]}: {proc.stderr[-500:]}")
    return proc


def _version_major(output: str) -> int:
    match = re.search(r"(\d+)\.", output or "")
    if not match:
        raise RuntimeError(f"cannot parse PostgreSQL tool version: {output!r}")
    return int(match.group(1))


def _tool_major(tool: str) -> int:
    return _version_major(_run([tool, "--version"]).stdout)


def _server_major(dsn: str) -> int:
    import psycopg

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SHOW server_version_num")
            row = cur.fetchone()
    if not row:
        raise RuntimeError("cannot read PostgreSQL server version")
    return int(row[0]) // 10000


def _check_client_major(tool: str, dsn: str) -> tuple[int, int]:
    client = _tool_major(tool)
    server = _server_major(dsn)
    if client != server:
        raise RuntimeError(
            f"{tool} major version {client} does not match PostgreSQL server major "
            f"{server}; install a matching PostgreSQL client"
        )
    return client, server


def _passphrase(value: str | None) -> str:
    passphrase = value or os.environ.get("SCIPAL_BACKUP_PASSPHRASE", "")
    if not passphrase:
        raise RuntimeError("SCIPAL_BACKUP_PASSPHRASE is required; refusing plaintext backup")
    return passphrase


def _pg_dump(dsn: str, plaintext: Path) -> None:
    _run([
        "pg_dump", dsn, "--format=custom", "--no-owner", "--no-acl",
        "--file", str(plaintext),
    ])


def _pg_restore_list(plaintext: Path) -> None:
    _run(["pg_restore", "--list", str(plaintext)])


def _pg_restore(dsn: str, plaintext: Path) -> None:
    _run([
        "pg_restore", "--clean", "--if-exists", "--no-owner", "--no-acl",
        "--dbname", dsn, str(plaintext),
    ])


def _encrypt(plaintext: Path, encrypted: Path, passphrase: str) -> None:
    _run(
        [
            "openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt",
            "-in", str(plaintext), "-out", str(encrypted),
            "-pass", "env:SCIPAL_BACKUP_PASSPHRASE",
        ],
        env={"SCIPAL_BACKUP_PASSPHRASE": passphrase},
    )


def _decrypt(encrypted: Path, plaintext: Path, passphrase: str) -> None:
    _run(
        [
            "openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2",
            "-in", str(encrypted), "-out", str(plaintext),
            "-pass", "env:SCIPAL_BACKUP_PASSPHRASE",
        ],
        env={"SCIPAL_BACKUP_PASSPHRASE": passphrase},
    )


def _arcname(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.name


def _write_config_archive(paths: Iterable[Path], archive: Path) -> list[str]:
    names: list[str] = []
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as handle:
        for path in paths:
            path = Path(path)
            if not path.is_file():
                continue
            name = _arcname(path)
            handle.write(path, name)
            names.append(name)
    return names


def _table_digest(dsn: str, table: str) -> str | None:
    import psycopg

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(f'SELECT * FROM {table}')
            except psycopg.Error:
                return None
            rows = cur.fetchall()
    payload = sorted(json.dumps(list(row), default=str, sort_keys=True) for row in rows)
    return hashlib.sha256("\n".join(payload).encode("utf-8")).hexdigest()


def _table_digests(dsn: str, tables: Iterable[str] = TABLE_DIGEST_TABLES) -> dict[str, str | None]:
    return {table: _table_digest(dsn, table) for table in tables}


def backup(
    dsn: str,
    dest_dir: Path,
    *,
    database_label: str = "core",
    passphrase: str | None = None,
    config_files: Iterable[Path] | None = None,
) -> dict[str, Any]:
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    label = database_label.strip() or "core"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    encrypted = dest_dir / f"{label}-{stamp}.dump.enc"
    if encrypted.exists():
        raise FileExistsError(f"refusing to overwrite backup: {encrypted}")
    secret = _passphrase(passphrase)
    client_major, server_major = _check_client_major("pg_dump", dsn)
    digests = _table_digests(dsn)
    with tempfile.TemporaryDirectory() as tmp:
        plaintext = Path(tmp) / f"{label}.dump"
        _pg_dump(dsn, plaintext)
        _pg_restore_list(plaintext)
        _encrypt(plaintext, encrypted, secret)
    config_archive = dest_dir / f"{label}-{stamp}_config.zip"
    config_names = _write_config_archive(
        list(config_files) if config_files is not None else list(DEFAULT_CONFIG_FILES),
        config_archive,
    )
    manifest = {
        "version": "1",
        "database_label": label,
        "dsn_env": "SCIPAL_CORE_DSN",
        "backup_file": str(encrypted),
        "backup_sha256": sha256(encrypted),
        "config_archive": str(config_archive),
        "config_sha256": sha256(config_archive),
        "config_files": config_names,
        "table_digests": digests,
        "pg_client_major": client_major,
        "server_major": server_major,
    }
    manifest_path = dest_dir / f"{label}-{stamp}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "manifest": str(manifest_path),
        "backup": str(encrypted),
        "config_archive": str(config_archive),
        "backup_sha256": manifest["backup_sha256"],
        "config_sha256": manifest["config_sha256"],
    }


def restore(
    manifest_path: Path,
    target_dsn: str,
    target_config_dir: Path,
    *,
    passphrase: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    if not force:
        raise ValueError("restore is destructive; pass force=True after verifying the target")
    if not target_dsn:
        raise ValueError("target_dsn is required for restore")
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    backup_file = Path(manifest["backup_file"])
    archive = Path(manifest["config_archive"])
    if not backup_file.is_file():
        raise FileNotFoundError(f"backup file not found: {backup_file}")
    if sha256(backup_file) != manifest["backup_sha256"]:
        raise ValueError("backup file sha256 mismatch")
    if not archive.is_file():
        raise FileNotFoundError(f"config archive not found: {archive}")
    if sha256(archive) != manifest["config_sha256"]:
        raise ValueError("config archive sha256 mismatch")
    secret = _passphrase(passphrase)
    _check_client_major("pg_restore", target_dsn)
    target_config_dir = Path(target_config_dir)
    target_config_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        plaintext = Path(tmp) / "restore.dump"
        _decrypt(backup_file, plaintext, secret)
        _pg_restore(target_dsn, plaintext)
    with zipfile.ZipFile(archive, "r") as handle:
        handle.extractall(target_config_dir)
    verify = verify_evidence_audit(manifest, target_dsn)
    return {
        "target": "postgresql",
        "config_dir": str(target_config_dir),
        "restored_files": manifest.get("config_files", []),
        "verify": verify,
    }


def verify_evidence_audit(manifest: Mapping[str, Any], target_dsn: str) -> dict[str, Any]:
    expected = dict(manifest.get("table_digests") or {})
    actual = _table_digests(target_dsn, expected.keys())
    details = {
        table: {
            "expected": expected.get(table),
            "actual": actual.get(table),
            "equal": expected.get(table) == actual.get(table),
        }
        for table in expected
    }
    return {"ok": all(item["equal"] for item in details.values()), "tables": details}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn-env", default="SCIPAL_CORE_DSN")
    parser.add_argument("--dest-dir", default=str(ROOT / "backups"))
    parser.add_argument("--label", default="core")
    parser.add_argument("--manifest", default="")
    parser.add_argument("--target-dsn-env", default="SCIPAL_RESTORE_DSN")
    parser.add_argument("--restore-config-dir", default=str(ROOT / "data" / "restored-config"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.manifest:
        report = restore(
            Path(args.manifest), os.environ.get(args.target_dsn_env, ""),
            Path(args.restore_config_dir), force=args.force,
        )
    else:
        dsn = os.environ.get(args.dsn_env, "")
        if not dsn:
            raise RuntimeError(f"{args.dsn_env} is not configured")
        report = backup(dsn, Path(args.dest_dir), database_label=args.label)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not args.manifest or report["verify"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
