"""Result manifest contract for runner outputs (B2).

A runner job may write result.json in its job directory.  Its ``artifacts``
list is a whitelist of files that SciPal may ingest; no arbitrary work-dir
scan happens.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable

from services.agents.contracts import ArtifactRef


class ArtifactManifestError(ValueError):
    """Invalid result manifest or unsafe artifact path."""


def collect_manifest_artifacts(
    job_dir: str | Path,
    manifest: dict[str, Any],
    sink: Callable[[str, bytes, str], Any],
) -> tuple[ArtifactRef, ...]:
    root = Path(job_dir).expanduser().resolve()
    if not isinstance(manifest, dict):
        raise ArtifactManifestError("result manifest must be an object")
    entries = manifest.get("artifacts")
    if entries is None:
        return ()
    if not isinstance(entries, list):
        raise ArtifactManifestError("manifest.artifacts must be a list")
    refs: list[ArtifactRef] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ArtifactManifestError("artifact entry must be an object")
        locator = str(entry.get("path") or entry.get("locator") or "").strip()
        if not locator or Path(locator).is_absolute():
            raise ArtifactManifestError("artifact path must be relative")
        target = (root / locator).resolve()
        if not target.is_relative_to(root):
            raise ArtifactManifestError("artifact path escapes job directory")
        if not target.is_file():
            raise ArtifactManifestError(f"artifact file not found: {locator}")
        data = target.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        artifact_id = str(entry.get("artifact_id") or f"art_{digest[:16]}")
        media_type = str(entry.get("media_type") or "application/octet-stream")
        role = str(entry.get("role") or "output")
        sink(artifact_id, data, media_type)
        refs.append(ArtifactRef(
            artifact_id=artifact_id,
            sha256=digest,
            media_type=media_type,
            role=role,
        ))
    return tuple(refs)
