"""Source hygiene: secret scanning and conservative license detection."""

from __future__ import annotations

import json
import re
from pathlib import Path

SECRET_PATTERNS = (
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\b")),
    (
        "assigned_secret",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret|token|password)\b\s*[:=]\s*"
            r"['\"][A-Za-z0-9_./+=-]{16,}['\"]"
        ),
    ),
)

LICENSES = (
    ("Apache-2.0", re.compile(r"Apache License\s*,?\s*Version 2\.0", re.I)),
    ("MIT", re.compile(r"\bMIT License\b|Permission is hereby granted, free of charge", re.I)),
    ("BSD-3-Clause", re.compile(r"BSD 3-Clause|Redistribution and use in source and binary forms", re.I)),
    ("GPL-3.0", re.compile(r"GNU GENERAL PUBLIC LICENSE\s+Version 3", re.I)),
    ("GPL-2.0", re.compile(r"GNU GENERAL PUBLIC LICENSE\s+Version 2", re.I)),
    ("MPL-2.0", re.compile(r"Mozilla Public License\s+Version 2\.0", re.I)),
)


def scan_secrets(text: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), 1):
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                found.append((number, kind))
    return found


def detect_license(repo: Path) -> str:
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING", "COPYING.txt"):
        path = repo / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")[:20000]
        except OSError:
            continue
        for identifier, pattern in LICENSES:
            if pattern.search(text):
                return identifier
    return ""


def is_vendored(rel: str) -> bool:
    parts = {part.lower() for part in rel.replace("\\", "/").split("/")}
    return bool(parts & {"vendor", "vendors", "third_party", "third-party", "external", "extern"})


def is_generated(rel: str) -> bool:
    lower = rel.lower()
    return (
        "/generated/" in f"/{lower}"
        or lower.endswith((".min.js", ".min.css", "_pb2.py", ".pb.go", ".g.dart"))
    )


def _component(name: str, version: str = "") -> dict:
    return {
        "type": "library",
        "name": (name or "").strip(),
        "version": (version or "").strip(),
    }


def _requirement_components(text: str) -> list[dict]:
    components = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        for marker in ("==", ">=", "<=", "~=", "!=", ">", "<"):
            if marker in line:
                name, _, version = line.partition(marker)
                components.append(_component(name.strip(), version.strip()))
                break
        else:
            components.append(_component(line.split("[")[0].strip()))
    return components


def build_sbom(repo: Path, *, name: str = "", version: str = "") -> dict:
    """Build a small CycloneDX-shaped SBOM from local manifests.

    This is deliberately dependency-manifest based (no network, no resolver).
    """
    repo = Path(repo)
    components: dict[tuple[str, str], dict] = {}

    def add(items: list[dict]) -> None:
        for item in items:
            key = (str(item.get("name") or "").lower(), str(item.get("version") or ""))
            if key[0]:
                components[key] = item

    for req in sorted(repo.glob("requirements*.txt")):
        try:
            add(_requirement_components(req.read_text(encoding="utf-8", errors="ignore")))
        except OSError:
            pass
    try:
        import tomllib
        pyproject = repo / "pyproject.toml"
        if pyproject.is_file():
            data = tomllib.loads(pyproject.read_text(encoding="utf-8", errors="ignore"))
            deps = list((data.get("project") or {}).get("dependencies") or [])
            for dep in deps:
                add(_requirement_components(str(dep)))
    except Exception:  # noqa: BLE001
        pass
    package_json = repo / "package.json"
    if package_json.is_file():
        try:
            data = json.loads(package_json.read_text(encoding="utf-8", errors="ignore"))
            for section in ("dependencies", "devDependencies"):
                for dep, ver in (data.get(section) or {}).items():
                    add([_component(dep, str(ver))])
        except Exception:  # noqa: BLE001
            pass
    env_file = repo / "environment.yml"
    if env_file.is_file():
        try:
            lines = env_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            for line in lines:
                stripped = line.strip()
                if stripped.startswith("- "):
                    add(_requirement_components(stripped[2:].strip()))
        except OSError:
            pass
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": name or repo.name,
                "version": version,
            }
        },
        "components": [components[key] for key in sorted(components)],
    }
