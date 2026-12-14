"""Rotate a SciPal tenant user's password without printing the old hash."""

from __future__ import annotations

import argparse
import os
import secrets
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.tenancy.service import hash_password  # noqa: E402


def _read_password_file(path: str) -> str:
    value = Path(path).read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError("password file is empty")
    return value


def _read_stdin_password() -> str:
    if sys.stdin.isatty():
        return ""
    value = sys.stdin.readline().strip()
    return value


def _write_private_password(password: str) -> Path:
    fd, name = tempfile.mkstemp(prefix="scipal-admin-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(password + "\n")
    os.chmod(name, 0o600)
    return Path(name)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", default="ui_admin")
    parser.add_argument("--password-file", default="")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    generated_path: Path | None = None
    try:
        password = _read_password_file(args.password_file) if args.password_file else _read_stdin_password()
    except (OSError, ValueError) as exc:
        print(f"cannot read password: {exc}", file=sys.stderr)
        return 2
    if not password:
        password = secrets.token_urlsafe(24)
        try:
            generated_path = _write_private_password(password)
        except OSError as exc:
            print(f"cannot write password file: {exc}", file=sys.stderr)
            return 2

    from services.db.pg_pool import auth_connection

    conn = auth_connection()
    try:
        row = conn.execute(
            "UPDATE users SET password_hash=%s WHERE username=%s RETURNING user_id",
            (hash_password(password), args.username),
        ).fetchone()
        conn.commit()
    finally:
        conn.close()
    if not row:
        if generated_path:
            generated_path.unlink(missing_ok=True)
        print(f"user not found: {args.username}", file=sys.stderr)
        return 1
    if generated_path:
        print(f"password_file={generated_path}")
        if not args.quiet:
            print("store it in the deployment secret manager, then delete the file")
    elif not args.quiet:
        print(f"rotated user={args.username} user_id={row['user_id']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
