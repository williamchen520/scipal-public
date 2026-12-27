#!/usr/bin/env python3
"""Run and verify the authoritative local pre-merge gate.

The gate runs the complete local CI (including the full unit test suite) and
records a commit-bound credential. GitHub Actions is optional evidence; this
credential is the local deterministic gate result.
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.test_resources import ExclusiveLock, ResourceError  # noqa: E402
from scripts.approve_exception import (  # noqa: E402
    DEFAULT_AUDIT_LOG as DEFAULT_EXCEPTION_AUDIT_LOG,
    SCHEMA as EXCEPTION_SCHEMA,
    credential_digest,
    verify_credential,
)

REPORT_SCHEMA = "scipal.local_merge_gate.v2"
LEGACY_SCHEMA = "scipal.local_merge_gate.v1"
BASELINE_REF = "github/dev"
EXPECTED_GITHUB_REPO = "github.com/williamchen520/sci-pal"
PYTHON_REQUIRED = (3, 12)
GATE_FILES = (
    "scripts/local_merge_gate.py",
    "scripts/local_ci.py",
    "scripts/run_tests.py",
    "scripts/test_runner_worker.py",
    "scripts/test_resources.py",
    "scripts/approve_exception.py",
    "tests/test_layers.json",
    "tests/test_suites.json",
)
TEST_MANIFEST_FILES = (
    "tests/test_layers.json",
    "tests/test_suites.json",
)
GATE_GUARD_FILES = tuple(
    path for path in GATE_FILES if path not in TEST_MANIFEST_FILES
)
DEPENDENCY_FILES = (
    "requirements.lock",
    "requirements.txt",
    "requirements-contract.txt",
)
TEST_RESULTS = "artifacts/local-ci-results.json"
TEST_SUMMARY = "artifacts/local-ci-tests.json"


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).strip()


def _git_bytes(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def _clean_tracked() -> bool:
    return not _git("status", "--porcelain", "--untracked-files=no")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _int_or(value: Any, default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes().replace(b"\r\n", b"\n"))


def _file_hashes(relative_paths: tuple[str, ...]) -> dict[str, str]:
    return {relative: _sha256_file(ROOT / relative) for relative in relative_paths}


def _aggregate_hashes(files: Mapping[str, str]) -> str:
    payload = json.dumps(dict(files), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return _sha256_bytes(payload.encode("utf-8"))


def _normalize_remote(url: str) -> str:
    value = url.strip().lower()
    if value.startswith("git@"):
        value = value[4:]
    for prefix in ("https://", "http://"):
        if value.startswith(prefix):
            value = value[len(prefix):]
    value = value.replace(":", "/", 1)
    if value.endswith(".git"):
        value = value[:-4]
    return value


def _baseline_remote_error() -> str:
    try:
        url = _git("remote", "get-url", "github")
    except subprocess.CalledProcessError:
        return "github remote is not configured"
    if _normalize_remote(url) != EXPECTED_GITHUB_REPO:
        return f"github remote is not the trusted repository: {url}"
    return ""


def _baseline_gate_files(ref: str = BASELINE_REF) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for relative in GATE_FILES:
        data = _git_bytes("show", f"{ref}:{relative}")
        hashes[relative] = _sha256_bytes(data.replace(b"\r\n", b"\n"))
    return hashes


def gate_change_files(
    current: Mapping[str, str],
    baseline: Mapping[str, str],
) -> list[str]:
    return sorted(
        path for path in set(current) | set(baseline)
        if current.get(path) != baseline.get(path)
    )


def _exception_audit_has_entry(
    audit_log: Path,
    credential: Mapping[str, Any],
) -> bool:
    if not audit_log.is_file():
        return False
    expected = credential_digest(dict(credential))
    try:
        lines = audit_log.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return False
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (
            record.get("entrypoint") == "human-cli"
            and record.get("credential_sha256") == expected
            and record.get("head_sha") == credential.get("head_sha")
        ):
            return True
    return False


def validate_exception_credential(
    credential: Mapping[str, Any],
    *,
    commit: str,
    base: str,
    passphrase: str,
    audit_log: Path,
    public_key_path: Path | None = None,
) -> list[str]:
    errors: list[str] = []
    if credential.get("schema") != EXCEPTION_SCHEMA:
        errors.append("exception credential schema is invalid")
    if str(credential.get("head_sha") or "") != commit:
        errors.append("exception credential head_sha does not match HEAD")
    if str(credential.get("base") or "") != base:
        errors.append("exception credential base does not match gate base")
    if str(credential.get("entrypoint") or "") != "human-cli":
        errors.append("exception credential was not created by human-cli")
    if str(credential.get("category") or "") not in {"gate_change", "bootstrap"}:
        errors.append("exception credential category is not gate_change/bootstrap")
    if not verify_credential(
        dict(credential),
        passphrase,
        public_key_path=public_key_path,
    ):
        errors.append("exception credential signature verification failed")
    if not _exception_audit_has_entry(audit_log, credential):
        errors.append("exception credential has no matching human-cli audit entry")
    return errors


def test_manifest_policy_errors(
    baseline_layers: Mapping[str, Any],
    current_layers: Mapping[str, Any],
    baseline_suites: Mapping[str, Any],
    current_suites: Mapping[str, Any],
) -> list[str]:
    errors: list[str] = []
    for module, layer in baseline_layers.items():
        if current_layers.get(module) != layer:
            errors.append(f"tests/test_layers.json: removed or changed module {module}")
    if baseline_suites.get("schema") != current_suites.get("schema"):
        errors.append("tests/test_suites.json: schema changed")
    if baseline_suites.get("default_suite") != current_suites.get("default_suite"):
        errors.append("tests/test_suites.json: default_suite changed")
    baseline_suite_rows = baseline_suites.get("suites") or {}
    current_suite_rows = current_suites.get("suites") or {}
    for name, config in baseline_suite_rows.items():
        if current_suite_rows.get(name) != config:
            errors.append(f"tests/test_suites.json: removed or changed suite {name}")
    baseline_env = {
        str(item.get("id")): item
        for item in baseline_suites.get("env_gated") or []
        if item.get("id")
    }
    current_env = {
        str(item.get("id")): item
        for item in current_suites.get("env_gated") or []
        if item.get("id")
    }
    for test_id, item in baseline_env.items():
        if current_env.get(test_id) != item:
            errors.append(f"tests/test_suites.json: removed or changed env gate {test_id}")
    return errors


def _test_target_digest(path: Path = ROOT / TEST_RESULTS) -> tuple[str, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    ids = sorted(
        str(item.get("id") or "")
        for item in data.get("tests", [])
        if str(item.get("id") or "")
    )
    return _sha256_bytes("\n".join(ids).encode("utf-8")), len(ids)


def _report_digest(report: Mapping[str, Any]) -> str:
    payload = {key: value for key, value in report.items() if key != "report_sha256"}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return _sha256_bytes(encoded.encode("utf-8"))


def build_report(
    *,
    commit: str,
    tree: str,
    base: str,
    merge_base_sha: str,
    status: str,
    local_ci_exit_code: int,
    summary: Mapping[str, Any],
    gate_files: Mapping[str, str],
    dependency_files: Mapping[str, str],
    test_target_sha256: str,
    test_target_count: int,
    exception_approval: Mapping[str, Any] | None = None,
    generated_at: str = "",
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "schema": REPORT_SCHEMA,
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "head_sha": commit,
        "commit": commit,
        "tree": tree,
        "base": base,
        "merge_base_sha": merge_base_sha,
        "status": status,
        "local_ci_exit_code": local_ci_exit_code,
        "runner_exit_code": _int_or(summary.get("exit_code"), -1),
        "tests_run": int(summary.get("tests_run") or 0),
        "tests_skipped": int(summary.get("tests_skipped") or 0),
        "failures": int(summary.get("failures") or 0),
        "errors": int(summary.get("errors") or 0),
        "python_version": platform.python_version(),
        "gate_files": dict(gate_files),
        "gate_script_sha256": str(gate_files.get("scripts/local_merge_gate.py") or ""),
        "gate_config_sha256": _aggregate_hashes(gate_files),
        "dependency_files": dict(dependency_files),
        "dependency_lock_sha256": _aggregate_hashes(dependency_files),
        "test_target_sha256": test_target_sha256,
        "test_target_count": test_target_count,
        "remote_actions_required": False,
        "note": "Local gate credential v2; GitHub Actions is optional remote evidence.",
    }
    if exception_approval:
        report["exception_approval"] = dict(exception_approval)
    report["report_sha256"] = _report_digest(report)
    return report


def verify_report(
    report: Mapping[str, Any],
    *,
    commit: str,
    tree: str,
    merge_base_sha: str,
    clean: bool,
    gate_files: Mapping[str, str],
    dependency_files: Mapping[str, str],
    test_target_sha256: str,
    test_target_count: int,
) -> list[str]:
    errors: list[str] = []
    if report.get("schema") != REPORT_SCHEMA:
        errors.append(f"gate report schema is not {REPORT_SCHEMA}")
    if report.get("status") != "passed":
        errors.append("gate report status is not passed")
    if str(report.get("head_sha") or "") != commit or str(report.get("commit") or "") != commit:
        errors.append("gate report head_sha/commit does not match HEAD")
    if str(report.get("tree") or "") != tree:
        errors.append("gate report tree does not match HEAD")
    if str(report.get("merge_base_sha") or "") != merge_base_sha:
        errors.append("gate report merge_base_sha does not match current base")
    if not clean:
        errors.append("tracked working tree is dirty")
    if not report.get("tests_run"):
        errors.append("gate report has no full test count")
    if int(report.get("tests_run") or 0) != int(test_target_count):
        errors.append("gate report tests_run does not match selected test target count")
    if int(report.get("failures") or 0) != 0 or int(report.get("errors") or 0) != 0:
        errors.append("gate report has failures or errors")
    if _int_or(report.get("runner_exit_code"), -1) != 0:
        errors.append("gate report runner_exit_code is not 0")
    if _int_or(report.get("local_ci_exit_code"), -1) != 0:
        errors.append("gate report local_ci_exit_code is not 0")
    if str(report.get("python_version") or "").split(".")[:2] != ["3", "12"]:
        errors.append("gate report Python version is not 3.12")
    if dict(report.get("gate_files") or {}) != dict(gate_files):
        errors.append("gate report gate_files hashes do not match current files")
    if str(report.get("gate_script_sha256") or "") != str(gate_files.get("scripts/local_merge_gate.py") or ""):
        errors.append("gate report gate_script_sha256 does not match current gate script")
    if str(report.get("gate_config_sha256") or "") != _aggregate_hashes(gate_files):
        errors.append("gate report gate_config_sha256 does not match current gate files")
    if dict(report.get("dependency_files") or {}) != dict(dependency_files):
        errors.append("gate report dependency_files hashes do not match current files")
    if str(report.get("dependency_lock_sha256") or "") != _aggregate_hashes(dependency_files):
        errors.append("gate report dependency_lock_sha256 does not match current files")
    if str(report.get("test_target_sha256") or "") != test_target_sha256:
        errors.append("gate report test_target_sha256 does not match selected tests")
    if int(report.get("test_target_count") or 0) != int(test_target_count):
        errors.append("gate report test_target_count does not match selected tests")
    if str(report.get("report_sha256") or "") != _report_digest(report):
        errors.append("gate report report_sha256 does not match report content")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--base", default="dev")
    parser.add_argument(
        "--report",
        default=str(ROOT / "artifacts" / "local-merge-gate.json"),
    )
    parser.add_argument("--exception-credential", default="")
    parser.add_argument("--exception-audit-log", default=str(DEFAULT_EXCEPTION_AUDIT_LOG))
    parser.add_argument("--exception-public-key", default="")
    args = parser.parse_args(argv)
    if sys.version_info[:2] != PYTHON_REQUIRED:
        print(
            f"LOCAL_MERGE_GATE_FAILED Python {PYTHON_REQUIRED[0]}.{PYTHON_REQUIRED[1]} required",
            file=sys.stderr,
        )
        return 2
    commit = _git("rev-parse", "HEAD")
    tree = _git("rev-parse", "HEAD^{tree}")
    try:
        merge_base_sha = _git("merge-base", "HEAD", args.base)
    except subprocess.CalledProcessError:
        print(f"LOCAL_MERGE_GATE_FAILED base ref not found: {args.base}", file=sys.stderr)
        return 1
    clean = _clean_tracked()
    gate_files = _file_hashes(GATE_FILES)
    dependency_files = _file_hashes(DEPENDENCY_FILES)
    report_path = Path(args.report)
    try:
        baseline_error = _baseline_remote_error()
        if baseline_error:
            raise ValueError(baseline_error)
        baseline_gate_files = _baseline_gate_files()
        baseline_layers = json.loads(
            _git_bytes("show", f"{BASELINE_REF}:tests/test_layers.json").decode("utf-8")
        )
        baseline_suites = json.loads(
            _git_bytes("show", f"{BASELINE_REF}:tests/test_suites.json").decode("utf-8")
        )
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f"LOCAL_MERGE_GATE_FAILED baseline unavailable: {exc}", file=sys.stderr)
        return 1
    current_layers = json.loads(
        (ROOT / "tests" / "test_layers.json").read_text(encoding="utf-8")
    )
    current_suites = json.loads(
        (ROOT / "tests" / "test_suites.json").read_text(encoding="utf-8")
    )
    test_manifest_errors = test_manifest_policy_errors(
        baseline_layers,
        current_layers,
        baseline_suites,
        current_suites,
    )
    changed_gate_files = gate_change_files(
        {path: gate_files[path] for path in GATE_GUARD_FILES},
        {path: baseline_gate_files[path] for path in GATE_GUARD_FILES},
    )
    approval_reasons = changed_gate_files + test_manifest_errors
    exception_approval: dict[str, Any] | None = None
    if approval_reasons:
        if args.exception_credential:
            try:
                credential = json.loads(
                    Path(args.exception_credential).read_text(encoding="utf-8-sig")
                )
                if not sys.stdin.isatty():
                    raise ValueError("interactive terminal required for exception verification")
                scheme = str(credential.get("signature_scheme") or "hmac-sha256")
                public_key_path = None
                if scheme == "ed25519":
                    if not args.exception_public_key:
                        raise ValueError("--exception-public-key is required for ed25519")
                    passphrase = ""
                    public_key_path = Path(args.exception_public_key)
                else:
                    passphrase = getpass.getpass("Exception approval passphrase: ")
                exception_errors = validate_exception_credential(
                    credential,
                    commit=commit,
                    base=args.base,
                    passphrase=passphrase,
                    audit_log=Path(args.exception_audit_log),
                    public_key_path=public_key_path,
                )
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                print(f"LOCAL_MERGE_GATE_FAILED exception credential: {exc}", file=sys.stderr)
                return 2
            if exception_errors:
                for error in exception_errors:
                    print(f"LOCAL_MERGE_GATE_FAILED {error}", file=sys.stderr)
                return 2
            exception_approval = {
                "schema": credential.get("schema"),
                "pr": credential.get("pr"),
                "head_sha": credential.get("head_sha"),
                "base": credential.get("base"),
                "category": credential.get("category"),
                "reason": credential.get("reason"),
                "actor": credential.get("actor"),
                "signature_scheme": str(credential.get("signature_scheme") or "hmac-sha256"),
                "public_key_sha256": credential.get("public_key_sha256"),
                "entrypoint": "human-cli",
                "credential_sha256": credential_digest(dict(credential)),
                "audit_log": str(Path(args.exception_audit_log)),
            }
            print(
                "LOCAL_MERGE_GATE_EXCEPTION_ACCEPTED "
                + ",".join(approval_reasons),
                file=sys.stderr,
            )
        else:
            report = build_report(
                commit=commit,
                tree=tree,
                base=args.base,
                merge_base_sha=merge_base_sha,
                status="human_approval_required",
                local_ci_exit_code=2,
                summary={},
                gate_files=gate_files,
                dependency_files=dependency_files,
                test_target_sha256="",
                test_target_count=0,
            )
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(
                "LOCAL_MERGE_GATE_HUMAN_APPROVAL_REQUIRED "
                + ",".join(approval_reasons),
                file=sys.stderr,
            )
            return 2
    if args.verify_only:
        if not report_path.is_file():
            print("LOCAL_MERGE_GATE_FAILED missing report", file=sys.stderr)
            return 1
        try:
            test_target_sha256, test_target_count = _test_target_digest()
        except (OSError, ValueError, json.JSONDecodeError):
            print("LOCAL_MERGE_GATE_FAILED missing test target results", file=sys.stderr)
            return 1
        try:
            report = json.loads(report_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"LOCAL_MERGE_GATE_FAILED invalid report: {exc}", file=sys.stderr)
            return 1
        errors = verify_report(
            report,
            commit=commit,
            tree=tree,
            merge_base_sha=merge_base_sha,
            clean=clean,
            gate_files=gate_files,
            dependency_files=dependency_files,
            test_target_sha256=test_target_sha256,
            test_target_count=test_target_count,
        )
        if errors:
            for error in errors:
                print(f"LOCAL_MERGE_GATE_FAILED {error}", file=sys.stderr)
            return 1
        print(
            f"LOCAL_MERGE_GATE_OK commit={commit[:12]} tests={report.get('tests_run')} "
            f"schema={report.get('schema')}"
        )
        return 0
    if not clean:
        print("LOCAL_MERGE_GATE_FAILED tracked working tree is dirty", file=sys.stderr)
        return 1
    lock = ExclusiveLock(ROOT / "artifacts" / "full-gate.lock")
    try:
        lock.acquire()
    except ResourceError as exc:
        print(f"LOCAL_MERGE_GATE_FAILED {exc}", file=sys.stderr)
        return 1
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "local_ci.py")],
            cwd=ROOT,
        )
        summary_path = ROOT / TEST_SUMMARY
        summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
        try:
            test_target_sha256, test_target_count = _test_target_digest()
        except (OSError, ValueError, json.JSONDecodeError):
            test_target_sha256, test_target_count = "", 0
        status = "passed" if (
            proc.returncode == 0
            and str(summary.get("status") or "") == "pass"
            and int(summary.get("tests_run") or 0) > 0
            and int(summary.get("failures") or 0) == 0
            and int(summary.get("errors") or 0) == 0
            and _int_or(summary.get("exit_code"), -1) == 0
            and int(summary.get("tests_run") or 0) == test_target_count
            and str(summary.get("commit") or "") == commit
            and str(summary.get("tree") or "") == tree
        ) else "failed"
        report = build_report(
            commit=commit,
            tree=tree,
            base=args.base,
            merge_base_sha=merge_base_sha,
            status=status,
            local_ci_exit_code=proc.returncode,
            summary=summary,
            gate_files=gate_files,
            dependency_files=dependency_files,
            test_target_sha256=test_target_sha256,
            test_target_count=test_target_count,
        )
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if status != "passed":
            print("LOCAL_MERGE_GATE_FAILED", file=sys.stderr)
            return 1
        print(f"LOCAL_MERGE_GATE_OK commit={commit[:12]} tests={report.get('tests_run')}")
        return 0
    finally:
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
