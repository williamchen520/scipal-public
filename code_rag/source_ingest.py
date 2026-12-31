"""B5: materialize GitHub/Zenodo/zip/package sources into a local snapshot.

The materializer never writes to the code DB. It produces a pinned local repo
plus license/SBOM metadata; code_rag.ingest is the indexing step.  This is a
CLI-only path and must receive trusted input; external URLs are still checked
for SSRF/redirect safety and option-like refs/locations are rejected.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from code_rag.source_meta import build_sbom, detect_license
from utils.safe_url import UnsafeUrlError, open_public_url, resolve_public_target

SAFE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@+-]{0,199}$")
SAFE_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+!-]{0,127}$")
SAFE_COMMIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:._-]{0,200}$")
SAFE_PACKAGE_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}(?:\[[A-Za-z0-9,._-]+\])?$"
)
MAX_DOWNLOAD_BYTES = 512 * 1024 * 1024
MAX_REDIRECTS = 5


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


def _safe_option(value: str, *, field: str, pattern: re.Pattern) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("-") or ".." in text or not pattern.fullmatch(text):
        raise SourceIngestError(f"invalid {field}: {value!r}")
    return text


def _safe_location(kind: str, location: str) -> str:
    text = str(location or "").strip()
    if not text or "\x00" in text or text.startswith("-"):
        raise SourceIngestError(f"invalid location: {location!r}")
    if kind == "github":
        parsed = urlparse(text)
        try:
            port = parsed.port
        except ValueError as exc:
            raise SourceIngestError("github location has an invalid port") from exc
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.hostname.lower() != "github.com"
            or parsed.username
            or parsed.password
            or port not in {None, 443}
            or not parsed.path.strip("/")
        ):
            raise SourceIngestError(
                "github location must be an https://github.com/owner/repo URL"
            )
    elif kind == "zenodo":
        parsed = urlparse(text)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            raise SourceIngestError(f"invalid URL: {location!r}")
    elif kind == "package" and not SAFE_PACKAGE_RE.fullmatch(text):
        raise SourceIngestError(f"invalid package name: {location!r}")
    return text


def _download(url: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open_public_url(
            url,
            timeout=120,
            follow_redirects=True,
            max_redirects=MAX_REDIRECTS,
        ) as response:
            if not 200 <= response.status < 300:
                raise SourceIngestError(f"download failed: HTTP {response.status}")
            with target.open("wb") as output:
                total = 0
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise SourceIngestError("download is too large")
                    output.write(chunk)
    except UnsafeUrlError as exc:
        raise SourceIngestError(str(exc)) from exc
    return target


def _git_commit(path: Path) -> str:
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def _pinned_git_env(host: str, port: int, ip: str) -> dict[str, str]:
    """Return a subprocess environment that pins git's HTTPS connection."""
    env = os.environ.copy()
    address = f"[{ip}]" if ":" in ip else ip
    try:
        count = int(env.get("GIT_CONFIG_COUNT", "0") or "0")
    except ValueError:
        count = 0
    env["GIT_CONFIG_COUNT"] = str(count + 2)
    env[f"GIT_CONFIG_KEY_{count}"] = "http.curloptResolve"
    env[f"GIT_CONFIG_VALUE_{count}"] = f"{host}:{port}:{address}"
    env[f"GIT_CONFIG_KEY_{count + 1}"] = "http.followRedirects"
    env[f"GIT_CONFIG_VALUE_{count + 1}"] = "false"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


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
    location = _safe_location(kind, location)
    ref = _safe_option(ref, field="ref", pattern=SAFE_REF_RE)
    package_version = _safe_option(
        package_version, field="package_version", pattern=SAFE_VERSION_RE,
    )
    commit = _safe_option(commit, field="commit", pattern=SAFE_COMMIT_RE)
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
        try:
            host, port, ip = resolve_public_target(location)
        except UnsafeUrlError as exc:
            raise SourceIngestError(str(exc)) from exc
        repo_path = destination
        command = ["git", "clone", "--depth", "1"]
        if ref:
            command += [f"--branch={ref}"]
        command += ["--", location, str(repo_path)]
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            env=_pinned_git_env(host, port, ip),
        )
        source_ref = ref
        commit_sha = commit or _git_commit(repo_path)
    else:
        package_dir = destination / "download"
        package_dir.mkdir()
        target = location if not package_version else f"{location}=={package_version}"
        subprocess.run(
            [
                sys.executable, "-m", "pip", "download", "--no-deps",
                "--dest", str(package_dir), "--", target,
            ],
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
