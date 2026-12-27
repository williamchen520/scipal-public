#!/usr/bin/env python3
"""Human-only exception approval CLI.

The passphrase is requested from an interactive terminal and is never read from
an environment variable or command line. Credentials and the append-only audit
log live outside the repository by default.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = "scipal.exception_approval.v1"
CATEGORIES = ("gate_change", "bootstrap", "policy_exception", "other")
DEFAULT_CREDENTIAL_DIR = Path.home() / ".scipal" / "exception-credentials"
DEFAULT_AUDIT_LOG = Path.home() / ".scipal" / "exception-approvals.jsonl"
KDF_ITERATIONS = 200_000
_HEAD_SHA = re.compile(r"^[0-9a-f]{40}$")
_FORBIDDEN_ACTION_TERMS = (
    "billing", "quota", "额度", "spend", "actions minutes", "runner quota",
)


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _derive_key(passphrase: str, salt_hex: str) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        passphrase.encode("utf-8"),
        bytes.fromhex(salt_hex),
        KDF_ITERATIONS,
        dklen=32,
    )


def validate_reason(category: str, reason: str) -> str:
    if category not in CATEGORIES:
        raise ValueError(f"unsupported exception category: {category}")
    text = reason.strip()
    if len(text) < 8:
        raise ValueError("exception reason must be at least 8 characters")
    lower = text.lower()
    if "github actions" in lower and any(term in lower for term in _FORBIDDEN_ACTION_TERMS):
        raise ValueError("GitHub Actions quota/billing is not an exception reason")
    return text


def build_credential(
    *,
    pr: int,
    head_sha: str,
    base: str,
    category: str,
    reason: str,
    passphrase: str,
    signing_key: Ed25519PrivateKey | None = None,
    actor: str = "",
    created_at: str = "",
) -> dict[str, Any]:
    if signing_key is None and len(passphrase) < 12:
        raise ValueError("passphrase must be at least 12 characters")
    if not _HEAD_SHA.fullmatch(head_sha.lower()):
        raise ValueError("head_sha must be a full 40-character git SHA")
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "pr": int(pr),
        "head_sha": head_sha.lower(),
        "base": base,
        "category": category,
        "reason": validate_reason(category, reason),
        "actor": actor or os.environ.get("USERNAME") or os.environ.get("USER") or getpass.getuser(),
        "entrypoint": "human-cli",
        "created_at": created_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "nonce": secrets.token_hex(16),
    }
    if signing_key is not None:
        public_pem = signing_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        payload["signature_scheme"] = "ed25519"
        payload["public_key_sha256"] = hashlib.sha256(public_pem).hexdigest()
        payload["signature"] = base64.b64encode(
            signing_key.sign(_canonical(payload).encode("utf-8"))
        ).decode("ascii")
    else:
        payload["signature_scheme"] = "hmac-sha256"
        payload["salt"] = secrets.token_hex(16)
        payload["kdf"] = "pbkdf2-sha256"
        payload["iterations"] = KDF_ITERATIONS
        payload["signature"] = hmac.new(
            _derive_key(passphrase, payload["salt"]),
            _canonical(payload).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
    return payload


def verify_credential(
    credential: dict[str, Any],
    passphrase: str = "",
    *,
    public_key_path: Path | None = None,
) -> bool:
    if credential.get("schema") != SCHEMA:
        return False
    signature = str(credential.get("signature") or "")
    payload = {key: value for key, value in credential.items() if key != "signature"}
    scheme = str(credential.get("signature_scheme") or "hmac-sha256")
    if scheme == "ed25519":
        if public_key_path is None:
            return False
        try:
            public_key = serialization.load_pem_public_key(public_key_path.read_bytes())
            if not isinstance(public_key, Ed25519PublicKey):
                return False
            public_pem = public_key.public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            if hashlib.sha256(public_pem).hexdigest() != credential.get("public_key_sha256"):
                return False
            public_key.verify(
                base64.b64decode(signature),
                _canonical(payload).encode("utf-8"),
            )
            return True
        except (OSError, ValueError, InvalidSignature):
            return False
    if scheme != "hmac-sha256":
        return False
    try:
        key = _derive_key(passphrase, str(payload.get("salt") or ""))
    except (TypeError, ValueError):
        return False
    expected = hmac.new(
        key,
        _canonical(payload).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return bool(signature) and hmac.compare_digest(signature, expected)


def credential_digest(credential: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(credential).encode("utf-8")).hexdigest()


def append_audit(
    path: Path,
    credential: dict[str, Any],
    credential_path: Path,
) -> dict[str, Any]:
    record = {
        "schema": "scipal.exception_approval_audit.v1",
        "action": "exception.approved",
        "entrypoint": "human-cli",
        "pr": credential["pr"],
        "head_sha": credential["head_sha"],
        "category": credential["category"],
        "actor": credential["actor"],
        "created_at": credential["created_at"],
        "credential_path": str(credential_path),
        "credential_sha256": credential_digest(credential),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return record


def _require_interactive() -> bool:
    if not sys.stdin.isatty():
        print("interactive terminal required for exception approval", file=sys.stderr)
        return False
    return True


def _prompt_passphrase(*, confirm: bool) -> str:
    value = getpass.getpass("Exception approval passphrase: ")
    if confirm:
        repeated = getpass.getpass("Confirm exception approval passphrase: ")
        if value != repeated:
            raise ValueError("passphrase confirmation does not match")
    if not value:
        raise ValueError("passphrase is required")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pr", type=int, default=0)
    parser.add_argument("--head-sha", default="")
    parser.add_argument("--base", default="dev")
    parser.add_argument("--category", choices=CATEGORIES, default="gate_change")
    parser.add_argument("--reason", default="")
    parser.add_argument("--credential-dir", default=str(DEFAULT_CREDENTIAL_DIR))
    parser.add_argument("--audit-log", default=str(DEFAULT_AUDIT_LOG))
    parser.add_argument("--signing-key", default="", help="encrypted Ed25519 PEM outside the repository")
    parser.add_argument("--public-key", default="", help="Ed25519 public key PEM for --verify")
    parser.add_argument("--verify", default="", help="verify an existing credential JSON")
    args = parser.parse_args(argv)

    if args.verify:
        if not _require_interactive():
            return 2
        try:
            credential = json.loads(Path(args.verify).read_text(encoding="utf-8-sig"))
            if str(credential.get("signature_scheme") or "hmac-sha256") == "ed25519":
                passphrase = ""
                public_key_path = Path(args.public_key) if args.public_key else None
            else:
                passphrase = _prompt_passphrase(confirm=False)
                public_key_path = None
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"EXCEPTION_APPROVAL_FAILED {exc}", file=sys.stderr)
            return 1
        ok = verify_credential(credential, passphrase, public_key_path=public_key_path)
        print("EXCEPTION_APPROVAL_OK" if ok else "EXCEPTION_APPROVAL_FAILED")
        return 0 if ok else 1

    if not args.pr or not args.head_sha or not args.reason:
        parser.error("--pr, --head-sha and --reason are required to create an approval")
    if not _require_interactive():
        return 2
    try:
        signing_key = None
        public_pem = b""
        if args.signing_key:
            key_path = Path(args.signing_key).resolve()
            if ROOT in key_path.parents:
                raise ValueError("signing key must live outside the repository")
            key_bytes = key_path.read_bytes()
            passphrase = _prompt_passphrase(confirm=False) if b"ENCRYPTED" in key_bytes else ""
            loaded = serialization.load_pem_private_key(
                key_bytes,
                password=passphrase.encode("utf-8") if passphrase else None,
            )
            if not isinstance(loaded, Ed25519PrivateKey):
                raise ValueError("signing key must be Ed25519")
            signing_key = loaded
            public_pem = signing_key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        else:
            passphrase = _prompt_passphrase(confirm=True)
        credential = build_credential(
            pr=args.pr,
            head_sha=args.head_sha,
            base=args.base,
            category=args.category,
            reason=args.reason,
            passphrase=passphrase,
            signing_key=signing_key,
        )
    except (ValueError, OSError) as exc:
        print(f"EXCEPTION_APPROVAL_FAILED {exc}", file=sys.stderr)
        return 2
    credential_path = Path(args.credential_dir) / (
        f"pr-{credential['pr']}-{credential['head_sha'][:12]}-{credential['nonce'][:8]}.json"
    )
    credential_path.parent.mkdir(parents=True, exist_ok=True)
    credential_path.write_text(
        json.dumps(credential, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    public_key_path = None
    if public_pem:
        public_key_path = credential_path.with_name(credential_path.stem + ".pub.pem")
        public_key_path.write_bytes(public_pem)
    append_audit(Path(args.audit_log), credential, credential_path)
    print(json.dumps({
        "ok": True,
        "credential_path": str(credential_path),
        "audit_log": str(args.audit_log),
        "credential_sha256": credential_digest(credential),
        "public_key_path": str(public_key_path) if public_key_path else "",
        "entrypoint": "human-cli",
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
