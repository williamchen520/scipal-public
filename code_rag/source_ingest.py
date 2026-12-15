"""B5: materialize GitHub/Zenodo/zip/package sources into a local snapshot.

The materializer never writes to the code DB. It produces a pinned local repo
plus license/SBOM metadata; code_rag.ingest is the indexing step.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from code_rag.source_meta import build_sbom, detect_license


class SourceIngestError(ValueError):
    pass


@dataclass(frozen=True)
class MaterializedSource:
    source_type: str
    repo_path: str
    repo_url: str
    ref: str
    commit_sha: str
    archive_sha256: str
    license: str
    sbom: dict

    def to_dict(self) -> dict:
        return {
            "source_type": self.source_type,
            "repo_path": self.repo_path,
            "repo_url": self.repo_url,
            "ref": self.ref,
            "commit_sha": self.commit_sha,
            "archive_sha256": self.archive_sha256,
            "license": self.license,
            "sbom": self.sbom,
        }


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _safe_target(dest: Path, name: str) -> Path:
    relative = Path(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise SourceIngestError(f"unsafe archive member: {name}")
    target = (dest / relative).resolve()
    if not target.is_relative_to(dest.resolve()):
        raise SourceIngestError(f"archive member escapes destination: {name}")
    return target


def _extract_zip(path: Path, dest: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise SourceIngestError("symlink archive members are not supported")
            target = _safe_target(dest, info.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def _extract_tar(path: Path, dest: Path) -> None:
    with tarfile.open(path, "r:*") as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            target = _safe_target(dest, member.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                continue
            with source, target.open("wb") as output:
                shutil.copyfileobj(source, output)


def _root(path: Path) -> Path:
    entries = [entry for entry in path.iterdir() if entry.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return path


def _download(url: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=120) as response, target.open("wb") as output:
        shutil.copyfileobj(response, output)
    return target


def _git_commit(path: Path) -> str:
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def materialize_source(
    source_type: str,
    location: str,
    work_dir: str | Path,
    *,
    ref: str = "",
    commit: str = "",
    package_version: str = "",
) -> MaterializedSource:
    kind = str(source_type or "").strip().lower()
    if kind not in {"github", "zenodo", "zip", "package"}:
        raise SourceIngestError(f"unsupported source_type: {source_type}")
    root = Path(work_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix=kind + "_", dir=root))
    archive_sha = ""
    repo_url = location
    package_version = str(package_version or "")
    if kind == "zip":
        archive = Path(location).expanduser().resolve()
        if not archive.is_file():
            raise SourceIngestError("zip source does not exist")
        archive_sha = _sha256_file(archive)
        _extract_zip(archive, destination)
        repo_path = _root(destination)
        source_ref = ref
        commit_sha = commit or archive_sha
        repo_url = location
    elif kind == "zenodo":
        archive = _download(location, destination / "source.zip")
        archive_sha = _sha256_file(archive)
        extract_dir = destination / "extract"
        extract_dir.mkdir()
        _extract_zip(archive, extract_dir)
        repo_path = _root(extract_dir)
        source_ref = ref
        commit_sha = commit or archive_sha
    elif kind == "github":
        repo_path = destination
        command = ["git", "clone", "--depth", "1"]
        if ref:
            command += ["--branch", ref]
        command += [location, str(repo_path)]
        subprocess.run(command, check=True, capture_output=True, text=True)
        source_ref = ref
        commit_sha = commit or _git_commit(repo_path)
    else:
        package_dir = destination / "download"
        package_dir.mkdir()
        target = location if not package_version else f"{location}=={package_version}"
        subprocess.run(
            [sys.executable, "-m", "pip", "download", "--no-deps", "--dest", str(package_dir), target],
            check=True, capture_output=True, text=True,
        )
        archives = sorted(package_dir.iterdir())
        if not archives:
            raise SourceIngestError("pip download produced no archive")
        archive = archives[0]
        archive_sha = _sha256_file(archive)
        extract_dir = destination / "extract"
        extract_dir.mkdir()
        if archive.suffix == ".whl":
            _extract_zip(archive, extract_dir)
        else:
            _extract_tar(archive, extract_dir)
        repo_path = _root(extract_dir)
        source_ref = package_version or ref
        commit_sha = commit or archive_sha
        repo_url = f"package:{location}@{package_version}" if package_version else f"package:{location}"
    return MaterializedSource(
        source_type=kind,
        repo_path=str(repo_path),
        repo_url=repo_url,
        ref=source_ref,
        commit_sha=commit_sha,
        archive_sha256=archive_sha,
        license=detect_license(repo_path),
        sbom=build_sbom(repo_path, name=repo_path.name, version=source_ref),
    )
