"""H5.5: validate a materialized RunnableScriptBundle in a hardened sandbox.

The validator checks the bundle hash and every materialized file first, then
uses a read-only, no-network, non-root container to check declared dependencies,
execute the declared entrypoint, run affected tests, and collect artifacts.
No host environment variables or secrets are passed into the container.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from code_rag.materializer import compute_bundle_hash

SCHEMA = "scipal.sandbox_validation.v1"
KIND = "sandbox_validation"
MAX_ARTIFACT_FILES = 50
MAX_ARTIFACT_BYTES = 5_000_000
OUTPUT_LIMIT = 8000
ENV_KEY = re.compile(r"^[A-Z_][A-Z0-9_]*$")
TEST_PATH = re.compile(r"^[A-Za-z0-9_./-]+$")
TEST_MODULE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")

_PY_DEP_PROBE = (
    "import importlib.metadata as m, json, os\n"
    "names=json.loads(os.environ.get('SCIPAL_SANDBOX_DEPENDENCIES') or '[]')\n"
    "installed={}\n"
    "missing=[]\n"
    "for name in names:\n"
    "    try:\n"
    "        installed[name]=m.version(name)\n"
    "    except Exception:\n"
    "        missing.append(name)\n"
    "print('SCIPAL_DEPS:'+json.dumps({'installed':installed,'missing':missing},"
    "sort_keys=True))\n"
)

_R_DEP_PROBE = (
    "names <- strsplit(Sys.getenv('SCIPAL_SANDBOX_DEPENDENCIES'), '\\n', fixed=TRUE)[[1]]\n"
    "for (p in names) {\n"
    "  if (!nzchar(p)) next\n"
    "  if (requireNamespace(p, quietly=TRUE)) {\n"
    "    cat('SCIPAL_DEPS:', p, '\\t', as.character(packageVersion(p)), '\\n', sep='')\n"
    "  } else {\n"
    "    cat('SCIPAL_DEPS:', p, '\\tMISSING\\n', sep='')\n"
    "  }\n"
    "}\n"
)


class SandboxValidationError(ValueError):
    """Stable failure code for an invalid bundle or validation request."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _tail(value: Any, limit: int = OUTPUT_LIMIT) -> str:
    if isinstance(value, bytes):
        text = value.decode("utf-8", errors="replace")
    else:
        text = str(value or "")
    return text[-limit:]


def _safe_bundle_path(value: Any) -> str:
    text = str(value or "")
    if (
        not text
        or "\\" in text
        or "\x00" in text
        or text.startswith("/")
        or re.match(r"^[A-Za-z]:", text)
    ):
        raise SandboxValidationError(
            "invalid_bundle_path", f"unsafe bundle file path: {text!r}"
        )
    parts = text.split("/")
    if any(part in {"", ".", "..", ".git"} for part in parts):
        raise SandboxValidationError(
            "invalid_bundle_path", f"unsafe bundle file path: {text!r}"
        )
    return text


def _verify_bundle_and_workspace(
    bundle: dict[str, Any],
    workspace_dir: str | Path,
) -> tuple[Path, str, dict[str, tuple[str, int]]]:
    if not isinstance(bundle, dict):
        raise SandboxValidationError("bundle_required", "bundle must be an object")
    if bundle.get("schema") != "scipal.runnable_script_bundle.v1":
        raise SandboxValidationError(
            "bundle_schema_mismatch", "unsupported runnable bundle schema"
        )
    if bundle.get("kind") != "runnable_script_bundle":
        raise SandboxValidationError(
            "bundle_kind_mismatch", "bundle kind is not runnable_script_bundle"
        )
    digest = compute_bundle_hash(bundle)
    if str(bundle.get("bundle_hash") or "") != "sha256:" + digest:
        raise SandboxValidationError(
            "bundle_hash_mismatch", "bundle hash does not match its contents"
        )
    if str(bundle.get("bundle_id") or "") != "bundle_" + digest[:16]:
        raise SandboxValidationError(
            "bundle_id_mismatch", "bundle id does not match its canonical hash"
        )
    rows = bundle.get("files")
    if not isinstance(rows, list) or not rows:
        raise SandboxValidationError(
            "bundle_files_required", "bundle must list at least one file"
        )
    expected: dict[str, tuple[str, int]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise SandboxValidationError(
                "invalid_bundle_file", "bundle file entries must be objects"
            )
        path = _safe_bundle_path(row.get("path"))
        if path in expected:
            raise SandboxValidationError(
                "duplicate_bundle_file", f"duplicate bundle file: {path}"
            )
        digest_value = str(row.get("sha256") or "").lower()
        size = row.get("size")
        status = str(row.get("status") or "")
        if not SHA256.fullmatch(digest_value):
            raise SandboxValidationError(
                "invalid_bundle_file", f"invalid sha256 for {path}"
            )
        if type(size) is not int or size < 0:
            raise SandboxValidationError(
                "invalid_bundle_file", f"invalid size for {path}"
            )
        if status not in {"updated", "added", "unchanged"}:
            raise SandboxValidationError(
                "invalid_bundle_file", f"invalid status for {path}"
            )
        expected[path] = (digest_value, size)

    workspace = Path(workspace_dir).expanduser().resolve()
    if not workspace.is_dir():
        raise SandboxValidationError(
            "workspace_not_found", f"workspace directory not found: {workspace}"
        )
    try:
        entries = sorted(workspace.rglob("*"))
    except OSError as exc:
        raise SandboxValidationError(
            "workspace_unreadable", f"unable to enumerate workspace: {exc}"
        ) from exc
    observed: dict[str, Path] = {}
    for entry in entries:
        if entry.is_symlink():
            raise SandboxValidationError(
                "workspace_symlink",
                f"workspace contains a symbolic link: {entry}",
            )
        if entry.is_file():
            observed[entry.relative_to(workspace).as_posix()] = entry
        elif not entry.is_dir():
            raise SandboxValidationError(
                "workspace_special_file",
                f"workspace contains a non-regular file: {entry}",
            )
    missing = sorted(set(expected) - set(observed))
    extra = sorted(set(observed) - set(expected))
    if missing:
        raise SandboxValidationError(
            "workspace_file_missing", f"workspace is missing files: {missing[:5]}"
        )
    if extra:
        raise SandboxValidationError(
            "workspace_extra_file", f"workspace has unlisted files: {extra[:5]}"
        )
    for path, (expected_hash, expected_size) in expected.items():
        try:
            data = observed[path].read_bytes()
        except OSError as exc:
            raise SandboxValidationError(
                "workspace_file_unreadable", f"unable to read {path}: {exc}"
            ) from exc
        digest_value = _sha256(data)
        if len(data) != expected_size or digest_value != expected_hash:
            raise SandboxValidationError(
                "workspace_file_hash_mismatch",
                f"workspace file does not match bundle: {path}",
            )
    return workspace, digest, expected


def _entry_command(bundle: dict[str, Any]) -> list[str] | None:
    command = bundle.get("run_command")
    if (
        not isinstance(command, list)
        or not command
        or any(not isinstance(item, str) or not item for item in command)
    ):
        return None
    return list(command)


def _test_command(
    bundle: dict[str, Any],
    workspace: Path,
) -> tuple[list[str] | None, str, str]:
    package = bundle.get("package") if isinstance(bundle.get("package"), dict) else {}
    language = str(package.get("language") or "").lower()
    raw_tests = bundle.get("tests")
    if raw_tests is None:
        raw_tests = []
    if not isinstance(raw_tests, list):
        raise SandboxValidationError(
            "invalid_bundle_tests", "bundle.tests must be a list"
        )
    tests = [str(item) for item in raw_tests]
    if not tests:
        return None, "tests_missing", "bundle declares no tests"

    def safe_path(target: str) -> bool:
        return bool(
            TEST_PATH.fullmatch(target)
            and not target.startswith("/")
            and ".." not in target.split("/")
        )

    if language == "python":
        for target in tests:
            if target.endswith(".py") or "/" in target:
                if not safe_path(target) or not (workspace / target).is_file():
                    return None, "tests_target_missing", f"test file not found: {target}"
            elif not TEST_MODULE.fullmatch(target):
                return None, "tests_target_invalid", f"invalid test target: {target}"
        return ["python", "-m", "unittest", "-v", *tests], "", ""
    if language == "r":
        preferred = [target for target in tests if target == "tests/testthat"]
        target = preferred[0] if preferred else tests[0]
        if not safe_path(target) or not (workspace / target).is_dir():
            return None, "tests_target_missing", f"R test directory not found: {target}"
        return (
            ["Rscript", "-e", f"testthat::test_dir('{target}')"],
            "",
            "",
        )
    if language == "nextflow":
        for target in tests:
            if not safe_path(target) or not (workspace / target).exists():
                return None, "tests_target_missing", f"Nextflow test target not found: {target}"
        preferred = next(
            (target for target in tests if target in {"tests", "nf-test"}),
            tests[0],
        )
        return ["nf-test", "test", preferred], "", ""
    return None, "tests_unsupported_language", f"unsupported test language: {language}"


NEXTFLOW_DIST_JAR = "/opt/nextflow-dist/nextflow-25.10.4-one.jar"


def _nextflow_execution_command(
    command: list[str],
    language: str,
) -> list[str]:
    if language != "nextflow" or not command:
        return command
    setup = (
        "set -eu; "
        "mkdir -p /tmp/nxf-home/framework/25.10.4 /tmp/nxf-home/plugins /tmp/nxf-temp /tmp/nxf-work /tmp/ws; "
        f"cp {NEXTFLOW_DIST_JAR} "
        "/tmp/nxf-home/framework/25.10.4/nextflow-25.10.4-one.jar; "
        "cp -a /opt/nextflow-plugins/plugins/nf-schema-2.5.1 /tmp/nxf-home/plugins/; "
        "cp -a /workspace/. /tmp/ws/; "
        "cd /tmp/ws; "
        'exec "$@"'
    )
    # Nextflow and nf-test write work/log/temp files into the project directory.
    # Run in a writable copy while the verified host workspace stays read-only.
    return ["/bin/sh", "-c", setup, "scipal-nextflow", *command]


def _dependency_name(value: Any) -> str:
    text = str(value or "").strip()
    text = text.split(";", 1)[0].strip()
    text = text.split("[", 1)[0].strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text):
        raise SandboxValidationError(
            "invalid_bundle_dependency", f"invalid dependency name: {value!r}"
        )
    return text


def _dependency_plan(
    bundle: dict[str, Any],
    *,
    check_optional: bool,
) -> dict[str, Any]:
    raw = bundle.get("dependencies")
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        raise SandboxValidationError(
            "invalid_bundle_dependencies", "bundle.dependencies must be a list"
        )
    python_names: list[str] = []
    r_names: list[str] = []
    optional_skipped: list[str] = []
    seen_python: set[str] = set()
    seen_r: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise SandboxValidationError(
                "invalid_bundle_dependency", "dependency entries must be objects"
            )
        name = _dependency_name(item.get("name"))
        source = str(item.get("source") or "")
        if (
            not check_optional
            and (
                (source.startswith("pyproject-") and source != "pyproject.toml")
                or source == "DESCRIPTION-suggests"
            )
        ):
            optional_skipped.append(name)
            continue
        if source == "DESCRIPTION":
            if name not in seen_r:
                r_names.append(name)
                seen_r.add(name)
        else:
            normalized = re.sub(r"[-_.]+", "-", name).lower()
            if normalized not in seen_python:
                python_names.append(name)
                seen_python.add(normalized)
    return {
        "python": python_names,
        "r": r_names,
        "optional_skipped": sorted(set(optional_skipped)),
    }


def _empty_dependencies() -> dict[str, Any]:
    return {
        "status": "not_run",
        "failure_code": "",
        "checked": [],
        "installed": {},
        "missing": [],
        "optional_skipped": [],
    }


def _empty_step() -> dict[str, Any]:
    return {
        "status": "not_run",
        "failure_code": "",
        "executed": False,
        "command": [],
        "exit_code": None,
        "duration_seconds": 0.0,
        "stdout": "",
        "stderr": "",
    }


def _base_result(bundle: dict[str, Any], digest: str, workspace: Path) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "kind": KIND,
        "status": "failed",
        "failure_code": "",
        "failures": [],
        "bundle_id": str(bundle.get("bundle_id") or ""),
        "bundle_hash": str(bundle.get("bundle_hash") or ""),
        "workspace_path": str(workspace),
        "image": "",
        "image_id": "",
        "scope": [],
        "dependencies": _empty_dependencies(),
        "entrypoint": _empty_step(),
        "tests": {**_empty_step(), "targets": []},
        "artifacts": [],
        "artifact_dir": "",
        "duration_seconds": 0.0,
        "provenance": {
            "bundle_hash": str(bundle.get("bundle_hash") or ""),
            "workspace_files_verified": True,
            "network": "none",
            "host_environment_passed": False,
            "artifact_sha256": "",
        },
    }


def _add_failure(result: dict[str, Any], code: str) -> None:
    if code and code not in result["failures"]:
        result["failures"].append(code)


def _finalize(result: dict[str, Any], started: float) -> dict[str, Any]:
    result["status"] = "passed" if not result["failures"] else "failed"
    result["failure_code"] = result["failures"][0] if result["failures"] else ""
    result["provenance"]["entrypoint_executed"] = bool(
        result["entrypoint"].get("executed")
    )
    result["provenance"]["tests_executed"] = bool(
        result["tests"].get("executed")
    )
    result["duration_seconds"] = round(time.perf_counter() - started, 2)
    return result


def _artifact_sha256(artifacts: list[dict[str, Any]]) -> str:
    canonical = json.dumps(
        sorted(
            (
                {"path": str(item.get("path") or ""), "sha256": str(item.get("sha256") or "")}
                for item in artifacts
            ),
            key=lambda item: item["path"],
        ),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return _sha256(canonical.encode("utf-8"))


def _collect_artifacts(root: Path) -> list[dict[str, Any]]:
    artifacts: list[dict[str, Any]] = []
    total = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        size = path.stat().st_size
        if size > MAX_ARTIFACT_BYTES - total or len(artifacts) >= MAX_ARTIFACT_FILES:
            continue
        data = path.read_bytes()
        artifacts.append({
            "path": path.relative_to(root).as_posix(),
            "size": size,
            "sha256": _sha256(data),
        })
        total += size
    return artifacts


def _prepare_artifact_dir(
    workspace: Path,
    artifact_dir: str | Path | None,
) -> tuple[Path, bool]:
    if artifact_dir is None:
        return Path(tempfile.mkdtemp(prefix="scipal-h55-artifacts-")).resolve(), True
    path = Path(artifact_dir).expanduser().resolve()
    if path.is_relative_to(workspace) or workspace.is_relative_to(path):
        raise SandboxValidationError(
            "artifact_dir_inside_workspace",
            "artifact directory must be separate from the workspace",
        )
    if path.exists():
        if not path.is_dir():
            raise SandboxValidationError(
                "artifact_dir_not_directory", f"artifact path is not a directory: {path}"
            )
        if any(path.iterdir()):
            raise SandboxValidationError(
                "artifact_dir_not_empty",
                "artifact directory must be empty to avoid stale artifacts",
            )
    else:
        path.mkdir(parents=True, exist_ok=True)
    try:
        path.chmod(0o777)
    except OSError:
        pass
    return path, False


def build_container_command(
    workdir: Path,
    image: str,
    command: list[str],
    timeout: int,
    *,
    artifact_dir: Path | None = None,
    environment: dict[str, str] | None = None,
    container_name: str = "",
    docker_bin: str = "docker",
) -> tuple[list[str], str]:
    """Build a hardened Docker command without shell interpolation."""
    if not command or any(not isinstance(item, str) or not item for item in command):
        raise SandboxValidationError(
            "invalid_command", "sandbox command must be a non-empty argv list"
        )
    name = container_name or f"scipal-h55-{uuid.uuid4().hex[:12]}"
    args = [
        docker_bin, "run", "--rm",
        "--name", name,
        "--network", "none",
        "--memory", "512m",
        "--cpus", "0.5",
        "--pids-limit", "128",
        "--read-only",
        "--tmpfs", "/tmp:rw,size=64m",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "--entrypoint", command[0],
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-e", f"SCIPAL_SANDBOX_TIMEOUT={timeout}",
        "-v", f"{workdir.resolve()}:/workspace:ro",
        "-w", "/workspace",
    ]
    if artifact_dir is not None:
        args.extend([
            "-v", f"{artifact_dir.resolve()}:/artifacts:rw",
            "-e", "SCIPAL_ARTIFACT_DIR=/artifacts",
        ])
    for key, value in sorted((environment or {}).items()):
        if not ENV_KEY.fullmatch(key):
            raise SandboxValidationError(
                "invalid_environment", f"invalid sandbox environment key: {key!r}"
            )
        args.extend(["-e", f"{key}={value}"])
    args.extend([image, *command[1:]])
    return args, name


def _run_container(
    docker_bin: str,
    command: list[str],
    *,
    timeout: int,
    name: str,
    phase: str,
) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        status = "passed" if process.returncode == 0 else "failed"
        return {
            "status": status,
            "failure_code": "" if status == "passed" else f"{phase}_failed",
            "exit_code": process.returncode,
            "duration_seconds": round(time.perf_counter() - started, 2),
            "stdout": _tail(process.stdout),
            "stderr": _tail(process.stderr),
        }
    except subprocess.TimeoutExpired as exc:
        for kill_args in (["kill", name], ["rm", "-f", name]):
            try:
                subprocess.run(
                    [docker_bin, *kill_args],
                    capture_output=True,
                    timeout=10,
                    check=False,
                )
            except Exception:  # noqa: BLE001
                pass
        return {
            "status": "timeout",
            "failure_code": f"{phase}_timeout",
            "exit_code": None,
            "duration_seconds": round(time.perf_counter() - started, 2),
            "stdout": _tail(exc.stdout),
            "stderr": _tail(exc.stderr),
        }
    except (FileNotFoundError, OSError) as exc:
        return {
            "status": "failed",
            "failure_code": "docker_unavailable",
            "exit_code": None,
            "duration_seconds": round(time.perf_counter() - started, 2),
            "stdout": "",
            "stderr": _tail(exc),
        }


def _inspect_image(docker_bin: str, image: str) -> str:
    try:
        process = subprocess.run(
            [docker_bin, "image", "inspect", "--format", "{{.Id}}", image],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except FileNotFoundError as exc:
        raise SandboxValidationError(
            "docker_unavailable", "docker executable was not found"
        ) from exc
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise SandboxValidationError(
            "docker_unavailable", f"unable to inspect sandbox image: {exc}"
        ) from exc
    return process.stdout.strip() if process.returncode == 0 else ""


def _normalize_digest(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text and not text.startswith("sha256:"):
        return "sha256:" + text
    return text


def _parse_python_probe(stdout: str, names: list[str]) -> tuple[dict[str, str], list[str]]:
    marker = "SCIPAL_DEPS:"
    for line in reversed(stdout.splitlines()):
        if line.startswith(marker):
            data = json.loads(line[len(marker):])
            installed = data.get("installed")
            missing = data.get("missing")
            if not isinstance(installed, dict) or not isinstance(missing, list):
                break
            installed = {str(k): str(v) for k, v in installed.items()}
            missing = [str(item) for item in missing]
            if set(names) - (set(installed) | set(missing)):
                break
            return installed, missing
    raise ValueError("dependency probe did not return complete JSON")


def _parse_r_probe(stdout: str, names: list[str]) -> tuple[dict[str, str], list[str]]:
    marker = "SCIPAL_DEPS:"
    installed: dict[str, str] = {}
    missing: list[str] = []
    for line in stdout.splitlines():
        if not line.startswith(marker):
            continue
        body = line[len(marker):]
        name, separator, version = body.partition("\t")
        if not separator or not name:
            raise ValueError("invalid R dependency probe output")
        if version.strip() == "MISSING":
            missing.append(name)
        else:
            installed[name] = version.strip()
    if set(names) - (set(installed) | set(missing)):
        raise ValueError("dependency probe did not report every package")
    return installed, missing


def _run_dependency_probe(
    docker_bin: str,
    image: str,
    workspace: Path,
    artifact_dir: Path,
    kind: str,
    names: list[str],
    timeout: int,
) -> dict[str, Any]:
    if not names:
        return {"status": "passed", "installed": {}, "missing": [], "probe": None}
    if kind == "python":
        command = ["python", "-c", _PY_DEP_PROBE]
        env = {"SCIPAL_SANDBOX_DEPENDENCIES": json.dumps(names, ensure_ascii=False)}
    else:
        command = ["Rscript", "-e", _R_DEP_PROBE]
        env = {"SCIPAL_SANDBOX_DEPENDENCIES": "\n".join(names)}
    name = f"scipal-h55-deps-{kind}-{uuid.uuid4().hex[:8]}"
    docker_command, _ = build_container_command(
        workspace, image, command, timeout,
        artifact_dir=artifact_dir, environment=env,
        container_name=name, docker_bin=docker_bin,
    )
    run = _run_container(
        docker_bin, docker_command, timeout=timeout, name=name,
        phase="dependency_probe",
    )
    probe = {
        **run,
        "language": kind,
        "command": command,
    }
    if run["status"] != "passed":
        return {
            "status": "failed",
            "failure_code": (
                "docker_unavailable"
                if run.get("failure_code") == "docker_unavailable"
                else "dependency_probe_timeout"
                if run["status"] == "timeout"
                else "dependency_probe_failed"
            ),
            "installed": {},
            "missing": [],
            "probe": probe,
        }
    try:
        parser = _parse_python_probe if kind == "python" else _parse_r_probe
        installed, missing = parser(run["stdout"], names)
    except (ValueError, json.JSONDecodeError, TypeError):
        return {
            "status": "failed",
            "failure_code": "dependency_probe_failed",
            "installed": {},
            "missing": [],
            "probe": probe,
        }
    return {
        "status": "failed" if missing else "passed",
        "failure_code": "dependencies_missing" if missing else "",
        "installed": installed,
        "missing": missing,
        "probe": probe,
    }


def _skip_step(status: str, failure_code: str = "") -> dict[str, Any]:
    return {
        **_empty_step(),
        "status": status,
        "failure_code": failure_code,
    }


def validate_bundle_in_sandbox(
    bundle: dict[str, Any],
    workspace_dir: str | Path,
    *,
    image: str = "",
    timeout: int = 120,
    run_entrypoint: bool = True,
    run_tests: bool = True,
    check_optional_dependencies: bool = False,
    artifact_dir: str | Path | None = None,
    docker_bin: str = "docker",
) -> dict[str, Any]:
    """Validate and execute a materialized bundle in a hardened container."""
    started = time.perf_counter()
    if type(timeout) is not int or timeout <= 0:
        raise SandboxValidationError("invalid_timeout", "timeout must be a positive integer")
    if not run_entrypoint and not run_tests:
        raise SandboxValidationError(
            "nothing_requested", "at least one of entrypoint or tests must be requested"
        )
    workspace, digest, _expected = _verify_bundle_and_workspace(bundle, workspace_dir)
    result = _base_result(bundle, digest, workspace)
    result["scope"] = ["dependencies"]
    if run_entrypoint:
        result["scope"].append("entrypoint")
    if run_tests:
        result["scope"].append("tests")

    entry_command = _entry_command(bundle)
    if run_entrypoint and entry_command is None:
        _add_failure(result, "entrypoint_missing")
    test_command: list[str] | None = None
    if run_tests:
        test_command, test_failure, test_message = _test_command(bundle, workspace)
        if test_failure:
            _add_failure(result, test_failure)
        result["tests"]["targets"] = [str(item) for item in (bundle.get("tests") or [])]
        result["tests"]["command"] = test_command or []
        if test_message:
            result["tests"]["stderr"] = test_message
    if result["failures"]:
        result["entrypoint"]["command"] = entry_command or []
        result["tests"]["command"] = test_command or []
        return _finalize(result, started)

    environment = bundle.get("environment")
    if not isinstance(environment, dict):
        environment = {}
    requested_image = str(
        image
        or bundle.get("image")
        or environment.get("runtime_image")
        or ""
    ).strip()
    if not requested_image or requested_image.startswith("-"):
        result["image"] = requested_image
        _add_failure(result, "image_required")
        return _finalize(result, started)
    result["image"] = requested_image
    try:
        actual_image_id = _inspect_image(docker_bin, requested_image)
    except SandboxValidationError as exc:
        result["image_id"] = ""
        _add_failure(result, exc.code)
        return _finalize(result, started)
    if not actual_image_id:
        _add_failure(result, "image_not_found")
        return _finalize(result, started)
    result["image_id"] = actual_image_id
    bundled_digest = _normalize_digest(bundle.get("image_digest"))
    if bundled_digest and bundled_digest != _normalize_digest(actual_image_id):
        _add_failure(result, "image_digest_mismatch")
        return _finalize(result, started)
    result["provenance"]["image"] = requested_image
    result["provenance"]["image_id"] = actual_image_id
    result["provenance"]["image_digest_matches"] = (
        bundled_digest == _normalize_digest(actual_image_id)
        if bundled_digest else None
    )
    bundle_package = (
        bundle.get("package") if isinstance(bundle.get("package"), dict) else {}
    )
    language = str(bundle_package.get("language") or "").lower()
    if language == "python":
        execution_environment = {
            "PYTHONPATH": "/workspace/src:/workspace",
            "NUMBA_CACHE_DIR": "/tmp/numba-cache",
            "MPLCONFIGDIR": "/tmp/matplotlib",
        }
    elif language == "nextflow":
        execution_environment = {
            "HOME": "/tmp",
            "NXF_HOME": "/tmp/nxf-home",
            "NXF_WORK": "/tmp/nxf-work",
            "NXF_TEMP": "/tmp/nxf-temp",
            "NXF_OFFLINE": "true",
        }
    else:
        execution_environment = {}

    dependency_plan = _dependency_plan(
        bundle, check_optional=check_optional_dependencies
    )
    result["dependencies"]["optional_skipped"] = dependency_plan["optional_skipped"]
    checked_names = sorted(set(dependency_plan["python"]) | set(dependency_plan["r"]))
    result["dependencies"]["checked"] = checked_names

    artifacts_path, own_artifacts = _prepare_artifact_dir(workspace, artifact_dir)
    if not own_artifacts:
        result["artifact_dir"] = str(artifacts_path)
    try:
        dependency_runs = []
        for kind, names in (
            ("python", dependency_plan["python"]),
            ("r", dependency_plan["r"]),
        ):
            if not names:
                continue
            run = _run_dependency_probe(
                docker_bin, requested_image, workspace, artifacts_path,
                kind, names, timeout,
            )
            dependency_runs.append(run)
        if not dependency_runs:
            result["dependencies"]["status"] = "not_applicable"
        else:
            installed: dict[str, str] = {}
            missing: list[str] = []
            probe_failures: list[str] = []
            for run in dependency_runs:
                installed.update(run.get("installed") or {})
                missing.extend(run.get("missing") or [])
                if run["status"] == "failed":
                    probe_failures.append(str(run["failure_code"]))
            result["dependencies"]["installed"] = installed
            result["dependencies"]["missing"] = sorted(set(missing))
            if probe_failures:
                result["dependencies"]["status"] = "failed"
                result["dependencies"]["failure_code"] = probe_failures[0]
            elif missing:
                result["dependencies"]["status"] = "failed"
                result["dependencies"]["failure_code"] = "dependencies_missing"
            else:
                result["dependencies"]["status"] = "passed"

        if result["dependencies"]["status"] == "failed":
            _add_failure(result, result["dependencies"]["failure_code"])
            if run_entrypoint:
                result["entrypoint"] = {
                    **_skip_step("skipped", "dependencies_failed"),
                    "command": entry_command or [],
                }
            if run_tests:
                result["tests"].update({
                    "status": "skipped",
                    "failure_code": "dependencies_failed",
                })
            else:
                result["tests"].update(_skip_step("not_requested"))
        else:
            if run_entrypoint:
                entry_name = f"scipal-h55-entry-{uuid.uuid4().hex[:8]}"
                entry_exec = _nextflow_execution_command(
                    entry_command or [], language
                )
                entry_docker, _ = build_container_command(
                    workspace, requested_image, entry_exec, timeout,
                    artifact_dir=artifacts_path,
                    environment=execution_environment,
                    container_name=entry_name, docker_bin=docker_bin,
                )
                entry_run = _run_container(
                    docker_bin, entry_docker, timeout=timeout,
                    name=entry_name, phase="entrypoint",
                )
                result["entrypoint"] = {
                    **entry_run,
                    "executed": True,
                    "command": entry_command or [],
                }
                if entry_run["status"] != "passed":
                    _add_failure(result, entry_run["failure_code"])
            elif not run_entrypoint:
                result["entrypoint"] = {
                    **_skip_step("not_requested"),
                    "command": entry_command or [],
                }

            if run_tests and test_command is not None:
                test_name = f"scipal-h55-tests-{uuid.uuid4().hex[:8]}"
                test_exec = _nextflow_execution_command(
                    test_command, language
                )
                test_docker, _ = build_container_command(
                    workspace, requested_image, test_exec, timeout,
                    artifact_dir=artifacts_path,
                    environment=execution_environment,
                    container_name=test_name, docker_bin=docker_bin,
                )
                test_run = _run_container(
                    docker_bin, test_docker, timeout=timeout,
                    name=test_name, phase="tests",
                )
                result["tests"].update({**test_run, "command": test_command})
                result["tests"]["executed"] = True
                package = (
                    bundle.get("package")
                    if isinstance(bundle.get("package"), dict)
                    else {}
                )
                if (
                    test_run["status"] == "passed"
                    and str(package.get("language") or "").lower() == "python"
                ):
                    counts = re.findall(
                        r"Ran\s+(\d+)\s+tests?",
                        test_run.get("stdout", "") + "\n" + test_run.get("stderr", ""),
                    )
                    if not counts or int(counts[-1]) == 0:
                        result["tests"]["status"] = "failed"
                        result["tests"]["failure_code"] = "tests_not_executed"
                        _add_failure(result, "tests_not_executed")
                if test_run["status"] != "passed":
                    _add_failure(result, test_run["failure_code"])
            else:
                result["tests"].update(_skip_step("not_requested"))

        artifacts = _collect_artifacts(artifacts_path)
        result["artifacts"] = artifacts
        result["provenance"]["artifact_sha256"] = _artifact_sha256(artifacts)
    finally:
        if own_artifacts:
            shutil.rmtree(artifacts_path, ignore_errors=True)
    return _finalize(result, started)


class SandboxValidator:
    """Small reusable facade over validate_bundle_in_sandbox."""

    def __init__(
        self,
        *,
        image: str = "",
        timeout: int = 120,
        run_entrypoint: bool = True,
        run_tests: bool = True,
        check_optional_dependencies: bool = False,
        artifact_dir: str | Path | None = None,
    ) -> None:
        self.image = image
        self.timeout = timeout
        self.run_entrypoint = run_entrypoint
        self.run_tests = run_tests
        self.check_optional_dependencies = check_optional_dependencies
        self.artifact_dir = artifact_dir

    def validate(
        self,
        bundle: dict[str, Any],
        workspace_dir: str | Path,
        **kwargs: Any,
    ) -> dict[str, Any]:
        options = {
            "image": self.image,
            "timeout": self.timeout,
            "run_entrypoint": self.run_entrypoint,
            "run_tests": self.run_tests,
            "check_optional_dependencies": self.check_optional_dependencies,
            "artifact_dir": self.artifact_dir,
        }
        options.update(kwargs)
        return validate_bundle_in_sandbox(bundle, workspace_dir, **options)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a materialized RunnableScriptBundle in a sandbox"
    )
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--image", default="")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--artifact-dir", default="")
    parser.add_argument("--skip-entrypoint", action="store_true")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--check-optional-dependencies", action="store_true")
    parser.add_argument("--docker-bin", default="docker")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        bundle = json.loads(Path(args.bundle).read_text(encoding="utf-8-sig"))
        result = validate_bundle_in_sandbox(
            bundle,
            args.workspace,
            image=args.image,
            timeout=args.timeout,
            run_entrypoint=not args.skip_entrypoint,
            run_tests=not args.skip_tests,
            check_optional_dependencies=args.check_optional_dependencies,
            artifact_dir=args.artifact_dir or None,
            docker_bin=args.docker_bin,
        )
    except SandboxValidationError as exc:
        print(json.dumps({"error": str(exc), "code": exc.code}))
        return 2
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc), "code": "invalid_input"}))
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"status={result['status']} failure={result['failure_code'] or '-'} "
            f"image_id={result['image_id'] or '-'}"
        )
        print(f"dependencies={result['dependencies']['status']} "
              f"entrypoint={result['entrypoint']['status']} "
              f"tests={result['tests']['status']}")
        for phase in ("entrypoint", "tests"):
            if result[phase].get("stdout"):
                print(result[phase]["stdout"])
            if result[phase].get("stderr"):
                print(result[phase]["stderr"])
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
