"""U0: safe multipart upload staging for imports."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

from services.imports import session
from services.imports.staging import tenant_staging_root
from services.security.path_guard import PathGuardError, resolve_within, safe_filename

ALLOWED_EXTENSIONS = {".html", ".htm", ".pdf", ".xml"}
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_FILES = 50
SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
TENANT_RE = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
CONTENT_HEAD_BYTES = 64 * 1024


def _tenant(value: str) -> str:
    tenant = str(value or "").strip().lower()
    if not TENANT_RE.fullmatch(tenant):
        raise UploadError("invalid tenant_id")
    return tenant


class UploadError(ValueError):
    """Invalid or unsafe upload."""


def staging_root(tenant_id: str = "default") -> Path:
    tenant = _tenant(tenant_id)
    return tenant_staging_root(tenant)


def source_root(tenant_id: str = "default") -> Path:
    """Only files below the tenant source root may be imported by path."""
    tenant = _tenant(tenant_id)
    raw = os.environ.get("SCIPAL_IMPORT_SOURCE_ROOT", "").strip()
    if raw:
        return (Path(raw).expanduser().resolve() / tenant)
    return (Path(__file__).resolve().parents[2] / "data" / "tenants" / tenant / "imports" / "source").resolve()


def _safe_name(name: str) -> str:
    try:
        cleaned = safe_filename(name)
    except PathGuardError as exc:
        raise UploadError(str(exc)) from exc
    if Path(cleaned).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise UploadError(f"unsupported extension: {cleaned}")
    return cleaned


def _validate_upload_content(path: Path, suffix: str) -> None:
    """Check magic/markup independently of the client-supplied MIME type."""
    with path.open("rb") as handle:
        head = handle.read(CONTENT_HEAD_BYTES)
    if not head:
        raise UploadError("empty file")
    if suffix == ".pdf":
        if not head.startswith(b"%PDF-"):
            raise UploadError("file content does not match PDF")
        return
    text = head.decode("utf-8", errors="ignore")
    lowered = text.lower()
    if "<!entity" in lowered:
        raise UploadError("entity declarations are not allowed")
    if suffix == ".xml" and "<!doctype" in lowered:
        raise UploadError("DOCTYPE is not allowed in XML")
    if suffix in {".html", ".htm"} and "<!doctype" in lowered:
        if "[" in lowered or "system" in lowered or "public" in lowered:
            raise UploadError("DTD subsets are not allowed in HTML")
    if "<" not in text:
        raise UploadError("file content does not look like markup")


def stage_trusted_file(
    source: str | Path, *, tenant_id: str, validate_content: bool = True,
) -> dict[str, str]:
    """Copy a server-side trusted file into the tenant staging root.

    Internal producers (watch, CLI batch, online ingest) must stage files in the
    same controlled root as HTTP uploads so import processing can always enforce
    one boundary.
    """
    src = Path(source)
    if not src.is_file():
        raise UploadError(f"file not found: {src}")
    if src.stat().st_size > MAX_FILE_BYTES:
        raise UploadError(f"file too large: {src.name}")
    name = _safe_name(src.name)
    target = staging_root(tenant_id) / uuid.uuid4().hex[:16] / name
    target.parent.mkdir(parents=True, exist_ok=False)
    digest = hashlib.sha256()
    with src.open("rb") as handle, target.open("wb") as dst:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            dst.write(chunk)
            digest.update(chunk)
    if validate_content:
        _validate_upload_content(target, target.suffix.lower())
    return {
        "uri": name,
        "staged_path": str(target),
        "content_hash": digest.hexdigest(),
    }


def save_uploaded_files(
    files: list[Any],
    *,
    tenant_id: str,
    library_id: str,
    origin: str = "dsh",
    created_by: str = "",
) -> dict[str, Any]:
    if not library_id:
        raise UploadError("library_id is required")
    if not files:
        raise UploadError("no files")
    if len(files) > MAX_FILES:
        raise UploadError(f"too many files (max {MAX_FILES})")

    batch_dir = staging_root(tenant_id) / uuid.uuid4().hex[:16]
    batch_dir.mkdir(parents=True, exist_ok=False)
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for uploaded in files:
            name = _safe_name(getattr(uploaded, "filename", ""))
            if name in seen:
                stem, suffix = Path(name).stem, Path(name).suffix
                index = 2
                while f"{stem}_{index}{suffix}" in seen:
                    index += 1
                name = f"{stem}_{index}{suffix}"
            seen.add(name)
            target = batch_dir / name
            total = 0
            with target.open("wb") as dst:
                while True:
                    chunk = uploaded.stream.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_FILE_BYTES:
                        raise UploadError(f"file too large: {name}")
                    dst.write(chunk)
            _validate_upload_content(target, Path(name).suffix.lower())
            digest = hashlib.sha256()
            with target.open("rb") as src:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    digest.update(chunk)
            items.append(
                {
                    "uri": name,
                    "staged_path": str(target),
                    "content_hash": digest.hexdigest(),
                }
            )
        return session.create_import(
            tenant_id=tenant_id,
            library_id=library_id,
            origin="dsh" if origin not in {"manual", "api"} else origin,
            items=items,
            created_by=created_by,
            allow_absolute_paths=True,
        )
    except Exception:
        shutil.rmtree(batch_dir, ignore_errors=True)
        raise


def save_local_paths(
    paths: list[str],
    *,
    tenant_id: str,
    library_id: str,
    origin: str = "dsh",
    created_by: str = "",
) -> dict[str, Any]:
    if not library_id:
        raise UploadError("library_id is required")
    if not paths:
        raise UploadError("no paths")
    if len(paths) > MAX_FILES:
        raise UploadError(f"too many files (max {MAX_FILES})")

    batch_dir = staging_root(tenant_id) / uuid.uuid4().hex[:16]
    batch_dir.mkdir(parents=True, exist_ok=False)
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for raw in paths:
            try:
                source = resolve_within(source_root(tenant_id), raw)
            except PathGuardError as exc:
                raise UploadError(str(exc)) from exc
            if not source.is_file():
                raise UploadError(f"file not found: {source}")
            if source.stat().st_size > MAX_FILE_BYTES:
                raise UploadError(f"file too large: {source.name}")
            name = _safe_name(source.name)
            if name in seen:
                stem, suffix = source.stem, source.suffix
                index = 2
                while f"{stem}_{index}{suffix}" in seen:
                    index += 1
                name = f"{stem}_{index}{suffix}"
            seen.add(name)
            target = batch_dir / name
            digest = hashlib.sha256()
            with source.open("rb") as src, target.open("wb") as dst:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    dst.write(chunk)
                    digest.update(chunk)
            _validate_upload_content(target, Path(name).suffix.lower())
            items.append(
                {
                    "uri": name,
                    "staged_path": str(target),
                    "content_hash": digest.hexdigest(),
                }
            )
        return session.create_import(
            tenant_id=tenant_id,
            library_id=library_id,
            origin="dsh" if origin not in {"manual", "api"} else origin,
            items=items,
            created_by=created_by,
            allow_absolute_paths=True,
        )
    except Exception:
        shutil.rmtree(batch_dir, ignore_errors=True)
        raise
