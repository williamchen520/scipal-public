"""Runtime validation and resolution for the pinned model manifest."""
from __future__ import annotations

import json
import hashlib
import os
import re
from pathlib import Path

REVISION_RE = re.compile(r"^[0-9a-f]{40}$")
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "models.lock.json"


class ModelLockError(RuntimeError):
    """models.lock.json is malformed or inconsistent."""


def validate_models_lock(path: str | Path | None = None) -> list[dict]:
    models = load_models_lock(path)
    return models


def load_models_lock(path: str | Path | None = None) -> list[dict]:
    target = Path(path) if path is not None else DEFAULT_PATH
    if not target.is_file():
        raise ModelLockError(f"model lock file is missing: {target}")
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ModelLockError(f"cannot read models.lock.json: {exc}") from exc
    models = data.get("models") if isinstance(data, dict) else None
    if not isinstance(models, list) or not models:
        raise ModelLockError("models.lock.json must list at least one model")
    seen: set[str] = set()
    for item in models:
        if not isinstance(item, dict):
            raise ModelLockError("model entry must be an object")
        name = str(item.get("name") or "").strip()
        revision = str(item.get("revision") or "").strip()
        if not name or name in seen:
            raise ModelLockError(f"invalid or duplicate model name: {name!r}")
        if not REVISION_RE.fullmatch(revision):
            raise ModelLockError(f"invalid model revision for {name}")
        files = item.get("files") or {}
        if not isinstance(files, dict):
            raise ModelLockError(f"files must be an object for {name}")
        for rel, digest in files.items():
            if not isinstance(rel, str) or not rel or not isinstance(digest, str):
                raise ModelLockError(f"invalid file hash entry for {name}")
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ModelLockError(f"invalid file sha256 for {name}: {rel}")
        seen.add(name)
    return models


def model_revision(name: str, *, env_name: str = "") -> str:
    """Return the locked revision, rejecting an environment override that drifts."""
    models = load_models_lock()
    entry = next((item for item in models if item.get("name") == name), None)
    if entry is None:
        raise ModelLockError(f"model is not pinned in models.lock.json: {name}")
    expected = str(entry["revision"])
    supplied = os.environ.get(env_name, "").strip() if env_name else ""
    if supplied and supplied != expected:
        raise ModelLockError(
            f"{env_name} differs from models.lock.json for {name}: "
            f"{supplied!r} != {expected!r}"
        )
    return expected


def validate_local_model_files(
    model_path: str | Path,
    name: str,
    *,
    lock_path: str | Path | None = None,
) -> None:
    """Verify a local model directory against the hashes in models.lock.json.

    Remote Hugging Face IDs are guarded by the pinned revision; when a local
    directory is selected, the weight/config files are checked directly.
    """
    target = Path(model_path).expanduser()
    if not target.is_dir():
        return
    models = load_models_lock(lock_path)
    entry = next((item for item in models if item.get("name") == name), None)
    if entry is None:
        raise ModelLockError(f"model is not pinned in models.lock.json: {name}")
    for rel, expected in (entry.get("files") or {}).items():
        candidate = target / rel
        if not candidate.is_file():
            raise ModelLockError(f"locked model file is missing: {candidate}")
        digest = hashlib.sha256()
        with candidate.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != expected:
            raise ModelLockError(
                f"model file hash mismatch for {name}/{rel}: {actual} != {expected}"
            )
