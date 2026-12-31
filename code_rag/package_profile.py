"""Deterministic package-level facts for Code Intelligence (C0)."""
from __future__ import annotations

import ast
import configparser
import hashlib
import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from code_rag.environments import detect as detect_environment
from code_rag.parsers import parse_nextflow, parse_r
from code_rag.source_meta import build_sbom, detect_license

MANIFEST_FILES = (
    "pyproject.toml", "setup.cfg", "setup.py", "requirements.txt",
    "environment.yml", "DESCRIPTION", "NAMESPACE", "renv.lock",
    "nextflow.config", "nextflow_schema.json", "package.json",
)
SKIP_PARTS = {".git", "tests", "test", "__pycache__", "node_modules", ".venv", "venv", "build", "dist"}
TEST_SKIP_PARTS = SKIP_PARTS - {"tests", "test"}
R_DEP_FIELDS = ("Depends", "Imports", "LinkingTo", "Suggests")
R_FIELDS = re.compile(r"^([A-Za-z][A-Za-z0-9._-]*):\s*(.*)$")


@dataclass(frozen=True)
class PackageProfile:
    package_name: str
    version: str
    language: str
    snapshot_id: str = ""
    commit: str = ""
    entrypoints: tuple[dict[str, str], ...] = ()
    public_api: tuple[dict[str, str], ...] = ()
    dependencies: tuple[dict[str, str], ...] = ()
    environment: dict[str, Any] = field(default_factory=dict)
    tests: tuple[str, ...] = ()
    manifests: tuple[dict[str, str], ...] = ()
    license: str = ""
    sbom: dict[str, Any] = field(default_factory=dict)
    profile_digest: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "package_name": self.package_name,
            "version": self.version,
            "language": self.language,
            "snapshot_id": self.snapshot_id,
            "commit": self.commit,
            "entrypoints": list(self.entrypoints),
            "public_api": list(self.public_api),
            "dependencies": list(self.dependencies),
            "environment": dict(self.environment),
            "tests": list(self.tests),
            "manifests": list(self.manifests),
            "license": self.license,
            "sbom": dict(self.sbom),
            "profile_digest": self.profile_digest,
        }


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _file_manifests(root: Path) -> tuple[dict[str, str], ...]:
    items = []
    for name in MANIFEST_FILES:
        path = root / name
        if path.is_file():
            items.append({"path": name, "sha256": _sha256(path)})
    return tuple(items)


def _requirement(value: str, source: str) -> dict[str, str] | None:
    text = value.split("#", 1)[0].strip()
    text = text.split(";", 1)[0].strip()
    if not text:
        return None
    name, version = text, ""
    for marker in ("==", ">=", "<=", "~=", "!=", ">", "<"):
        if marker in text:
            name, _, version = text.partition(marker)
            break
    name = name.split("[", 1)[0].strip()
    if not name:
        return None
    return {"name": name, "version": version.strip(), "source": source}


def _python_project(root: Path) -> tuple[str, str, list[dict[str, str]], list[dict[str, str]]]:
    path = root / "pyproject.toml"
    if not path.is_file():
        return "", "", [], []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig", errors="ignore"))
    except Exception:
        return "", "", [], []
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    tool = data.get("tool") if isinstance(data.get("tool"), dict) else {}
    poetry = tool.get("poetry") if isinstance(tool.get("poetry"), dict) else {}
    name = str(project.get("name") or poetry.get("name") or "")
    version = str(project.get("version") or poetry.get("version") or "")
    scripts = project.get("scripts") or poetry.get("scripts") or {}
    entrypoints = [
        {"name": str(key), "target": str(value), "source": "pyproject.toml"}
        for key, value in (scripts.items() if isinstance(scripts, dict) else ())
    ]
    dependencies: list[dict[str, str]] = []
    for value in project.get("dependencies") or ():
        item = _requirement(str(value), "pyproject.toml")
        if item:
            dependencies.append(item)
    optional = project.get("optional-dependencies") or {}
    if isinstance(optional, dict):
        for group, values in optional.items():
            for value in values or ():
                item = _requirement(str(value), f"pyproject-{group}")
                if item:
                    dependencies.append(item)
    return name, version, entrypoints, dependencies


def _python_public_api(root: Path) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    inits: list[Path] = []
    if (root / "__init__.py").is_file():
        inits.append(root / "__init__.py")
    inits += sorted(root.glob("*/__init__.py"))
    inits += sorted(root.glob("src/*/__init__.py"))
    seen: set[tuple[str, str]] = set()
    for init in inits:
        if any(part in SKIP_PARTS for part in init.relative_to(root).parts):
            continue
        try:
            tree = ast.parse(init.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        names: list[tuple[str, str]] = []
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(target, ast.Name) and target.id == "__all__" for target in targets):
                    value = node.value
                    if isinstance(value, (ast.List, ast.Tuple)):
                        for item in value.elts:
                            if isinstance(item, ast.Constant) and isinstance(item.value, str):
                                names.append((item.value, "export"))
        if not names:
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if not node.name.startswith("_"):
                        names.append((node.name, "class" if isinstance(node, ast.ClassDef) else "function"))
        rel = _rel(root, init)
        for name, kind in names:
            key = (name, rel)
            if key in seen:
                continue
            seen.add(key)
            result.append({"name": name, "kind": kind, "path": rel})
    return sorted(result, key=lambda item: (item["path"], item["name"], item["kind"]))


def _python_version_from_init(root: Path) -> str:
    for init in sorted(root.glob("*/__init__.py")) + sorted(root.glob("src/*/__init__.py")):
        try:
            tree = ast.parse(init.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "__version__":
                        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                            return node.value.value
    return ""


def _setup_cfg_version(root: Path) -> str:
    path = root / "setup.cfg"
    if not path.is_file():
        return ""
    parser = configparser.ConfigParser()
    try:
        parser.read(path, encoding="utf-8")
    except Exception:
        return ""
    return parser.get("metadata", "version", fallback="")


def _r_fields(path: Path) -> dict[str, str]:
    fields: dict[str, str] = {}
    current = ""
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = R_FIELDS.match(line)
        if match:
            current = match.group(1)
            fields[current] = match.group(2).strip()
        elif current and line[:1].isspace():
            fields[current] = (fields[current] + " " + line.strip()).strip()
    return fields


def _split_r_deps(value: str) -> list[str]:
    names = []
    for part in value.split(","):
        name = part.split("(", 1)[0].strip()
        if name and name not in names:
            names.append(name)
    return names


def _r_namespace(root: Path) -> list[str]:
    path = root / "NAMESPACE"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="ignore")
    names: list[str] = []
    for match in re.finditer(r"export\((.*?)\)", text, re.DOTALL):
        for item in match.group(1).split(","):
            name = item.strip().strip("'\"")
            if name and name not in names:
                names.append(name)
    return names


def _r_public_api(root: Path) -> list[dict[str, str]]:
    names = _r_namespace(root)
    if names:
        return [{"name": name, "kind": "export", "path": "NAMESPACE"} for name in sorted(names)]
    result: list[dict[str, str]] = []
    r_dir = root / "R"
    r_files = sorted(r_dir.glob("*.R")) + sorted(r_dir.glob("*.r")) if r_dir.is_dir() else ()
    for path in r_files:
        units, _ = parse_r(path.read_text(encoding="utf-8", errors="ignore"), _rel(root, path))
        for unit in units:
            if unit.unit_type == "function" and not unit.symbol_name.startswith("."):
                result.append({
                    "name": unit.symbol_name, "kind": "function", "path": _rel(root, path),
                })
    return sorted(result, key=lambda item: (item["name"], item["path"]))


def _nextflow_manifest(root: Path) -> tuple[str, str]:
    path = root / "nextflow.config"
    if not path.is_file():
        return "", ""
    text = path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"manifest\s*\{(.*?)\}", text, re.DOTALL)
    if not match:
        return "", ""
    block = match.group(1)
    name = re.search(r"\bname\s*=\s*['\"]([^'\"]+)['\"]", block)
    version = re.search(r"\bversion\s*=\s*['\"]([^'\"]+)['\"]", block)
    return (name.group(1) if name else "", version.group(1) if version else "")


def _nextflow_public_api(root: Path) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for path in sorted(root.rglob("*.nf")):
        if any(part in SKIP_PARTS for part in path.relative_to(root).parts):
            continue
        if path.name.endswith(".test.nf"):
            continue
        units, _ = parse_nextflow(path.read_text(encoding="utf-8", errors="ignore"), _rel(root, path))
        for unit in units:
            if unit.unit_type in {"process", "workflow"}:
                result.append({
                    "name": unit.symbol_name, "kind": unit.unit_type, "path": _rel(root, path),
                })
    return sorted(result, key=lambda item: (item["kind"], item["name"], item["path"]))


def _find_tests(root: Path, language: str) -> tuple[str, ...]:
    found: set[str] = set()
    if language in {"python", "mixed"}:
        for pattern in ("test_*.py", "*_test.py"):
            for path in root.rglob(pattern):
                if not any(part in TEST_SKIP_PARTS for part in path.relative_to(root).parts):
                    found.add(_rel(root, path))
    if language in {"r", "mixed"}:
        for name in ("tests", "tests/testthat"):
            if (root / name).is_dir():
                found.add(name)
    if language in {"nextflow", "mixed"}:
        for name in ("tests", "nf-test"):
            if (root / name).is_dir():
                found.add(name)
        for path in root.glob("*.test.nf"):
            found.add(_rel(root, path))
    return tuple(sorted(found))


def _detect_language(root: Path, requested: str) -> str:
    if requested and requested.lower() not in {"auto", ""}:
        return requested.lower()
    detected: list[str] = []
    if (root / "nextflow.config").is_file() or any(root.glob("*.nf")):
        detected.append("nextflow")
    if (root / "DESCRIPTION").is_file() or (root / "NAMESPACE").is_file():
        detected.append("r")
    if (
        (root / "pyproject.toml").is_file()
        or (root / "setup.py").is_file()
        or (root / "setup.cfg").is_file()
        or any(root.glob("*.py"))
    ):
        detected.append("python")
    if len(detected) == 1:
        return detected[0]
    if len(detected) > 1:
        return "mixed"
    return "unknown"


def _dedupe_dependencies(items: list[dict[str, str]]) -> tuple[dict[str, str], ...]:
    seen: set[tuple[str, str, str]] = set()
    result = []
    for item in sorted(items, key=lambda value: (value["name"].lower(), value["source"], value["version"])):
        key = (item["name"].lower(), item["version"], item["source"])
        if key not in seen:
            seen.add(key)
            result.append(item)
    return tuple(result)


def build_package_profile(
    root: str | Path, *, language: str = "auto", snapshot_id: str = "",
    commit: str = "",
) -> PackageProfile:
    root = Path(root).resolve()
    detected = _detect_language(root, language)
    manifests = _file_manifests(root)
    py_name, py_version, py_entrypoints, py_deps = _python_project(root)
    py_version = py_version or _setup_cfg_version(root) or _python_version_from_init(root)

    r_fields = _r_fields(root / "DESCRIPTION") if (root / "DESCRIPTION").is_file() else {}
    r_deps = [
        {
            "name": name,
            "version": "",
            "source": (
                "DESCRIPTION-suggests"
                if field == "Suggests"
                else "DESCRIPTION"
            ),
        }
        for field in R_DEP_FIELDS
        for name in _split_r_deps(r_fields.get(field, ""))
        if not (field == "Depends" and name == "R")
    ]
    nf_name, nf_version = _nextflow_manifest(root)
    nextflow_api = _nextflow_public_api(root)
    entrypoints = list(py_entrypoints)
    if detected in {"nextflow", "mixed"}:
        for item in nextflow_api:
            if item["kind"] == "workflow":
                entrypoints.append({"name": item["name"], "target": item["path"], "source": "nextflow"})
    name = py_name or r_fields.get("Package", "") or nf_name or root.name
    version = py_version or r_fields.get("Version", "") or nf_version or commit
    public_api = (
        (_python_public_api(root) if detected in {"python", "mixed"} else [])
        + (_r_public_api(root) if detected in {"r", "mixed"} else [])
        + (nextflow_api if detected in {"nextflow", "mixed"} else [])
    )
    dependencies = list(py_deps) + r_deps
    for path in sorted(root.glob("requirements*.txt")):
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            item = _requirement(line, path.name)
            if item:
                dependencies.append(item)
    sbom = build_sbom(root, name=name, version=version)
    components = {
        (str(item.get("name") or "").lower(), str(item.get("version") or ""))
        for item in sbom.get("components", [])
    }
    for dependency in dependencies:
        key = (dependency["name"].lower(), dependency["version"])
        if key not in components:
            components.add(key)
            sbom.setdefault("components", []).append({
                "type": "library", "name": dependency["name"],
                "version": dependency["version"],
            })
    sbom["components"] = sorted(
        sbom.get("components", []),
        key=lambda item: (str(item.get("name") or "").lower(), str(item.get("version") or "")),
    )
    environment = detect_environment(root, language=detected, ref=commit)
    environment["environment_id"] = "env_" + hashlib.sha256(
        (
            f"{snapshot_id or commit or root.name}|"
            f"{environment.get('manifest_path', '')}|"
            f"{environment.get('manifest_hash', '')}"
        ).encode("utf-8")
    ).hexdigest()[:24]
    license_name = str(r_fields.get("License") or "").strip() or detect_license(root)
    payload = {
        "package_name": name,
        "version": version,
        "language": detected,
        "snapshot_id": snapshot_id,
        "commit": commit,
        "entrypoints": sorted(entrypoints, key=lambda item: (item["name"], item.get("target", ""))),
        "public_api": sorted(public_api, key=lambda item: (item["path"], item["name"], item["kind"])),
        "dependencies": list(_dedupe_dependencies(dependencies)),
        "environment": environment,
        "tests": list(_find_tests(root, detected)),
        "manifests": list(manifests),
        "license": license_name,
        "sbom": sbom,
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return PackageProfile(
        package_name=payload["package_name"], version=payload["version"],
        language=payload["language"], snapshot_id=payload["snapshot_id"],
        commit=payload["commit"], entrypoints=tuple(payload["entrypoints"]),
        public_api=tuple(payload["public_api"]), dependencies=tuple(payload["dependencies"]),
        environment=payload["environment"], tests=tuple(payload["tests"]),
        manifests=tuple(payload["manifests"]), license=payload["license"],
        sbom=payload["sbom"], profile_digest=digest,
    )
