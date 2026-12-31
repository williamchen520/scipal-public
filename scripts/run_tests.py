#!/usr/bin/env python3
"""Run unittest with suite/shard/worker selection and duration artifacts."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_LINE = re.compile(r"^(\S+) \(([^)]+)\) \.\.\. (ok|FAIL|ERROR|skipped.*)$")
ENV_SUITES = {"env", "env-pg", "env-runtime", "env-os", "e2e", "perf-eval"}
SUITE_CHOICES = ("unit", "unit-default", "all", "env", "env-pg", "env-runtime", "env-os", "e2e", "perf-eval")


def _git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _parse_verbose(text: str) -> list[dict]:
    tests = []
    for line in text.splitlines():
        match = TEST_LINE.match(line.strip())
        if not match:
            continue
        name, module, status = match.groups()
        tests.append({
            "id": module,
            "status": "pass" if status == "ok" else "skip" if status.startswith("skipped") else "fail",
        })
    return tests


def _parse_shard(spec: str) -> tuple[int, int]:
    try:
        index_text, total_text = spec.split("/", 1)
        index, total = int(index_text), int(total_text)
    except (ValueError, AttributeError) as exc:
        raise ValueError("shard must look like INDEX/TOTAL, e.g. 1/4") from exc
    if total < 1 or index < 1 or index > total:
        raise ValueError("shard requires 1 <= INDEX <= TOTAL and TOTAL >= 1")
    return index, total


def _run_worker(
    index: int,
    total: int,
    args: argparse.Namespace,
    result_path: Path,
    child_env: dict[str, str],
) -> dict:
    worker_env = dict(child_env)
    base_project = str(worker_env.get("SCIPAL_TEST_DOCKER_PROJECT") or "scipal-test")
    worker_env["SCIPAL_TEST_DOCKER_PROJECT"] = f"{base_project}-{index}"
    command = [
        sys.executable,
        str(ROOT / "scripts" / "test_runner_worker.py"),
        "--suite",
        args.suite,
        "--pattern",
        args.pattern,
        "--modules",
        args.modules,
        "--layer",
        args.layer,
        "--shard",
        f"{index}/{total}",
        "--results",
        str(result_path),
    ]
    started = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(
            command,
            cwd=ROOT,
            env=worker_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout if args.timeout > 0 else None,
        )
        code = proc.returncode
        stdout, stderr = proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        code = 124
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
    return {
        "index": index,
        "total": total,
        "exit_code": code,
        "timed_out": timed_out,
        "duration_seconds": round(time.perf_counter() - started, 3),
        "stdout": stdout,
        "stderr": stderr,
        "result_path": str(result_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--modules", default="", help="comma-separated test module names")
    parser.add_argument("--layer", default="all", help="layer name(s), comma-separated, or all")
    parser.add_argument("--output", default="artifacts/test-duration.json")
    parser.add_argument("--results", default="", help="write per-test status JSON")
    parser.add_argument("--env-file", default="")
    parser.add_argument("--require-test-db", action="store_true")
    parser.add_argument("--suite", default="unit", choices=SUITE_CHOICES)
    parser.add_argument("--workers", type=int, default=None, help="worker count; default 1 or SCIPAL_TEST_WORKERS")
    parser.add_argument("--shard", default="", help="run one shard as INDEX/TOTAL")
    parser.add_argument("--timeout", type=float, default=0, help="per-worker timeout in seconds; 0 disables")
    parser.add_argument("--lock", action="store_true", help="exclusive lock for one full-gate run")
    parser.add_argument("--lock-path", default="")
    parser.add_argument("--log", default="artifacts/test-run.log", help="write worker stdout/stderr log")
    args = parser.parse_args()

    if args.timeout < 0:
        parser.error("--timeout must be >= 0")
    if args.suite in ENV_SUITES and not args.env_file:
        print(json.dumps({"ok": False, "error": f"--suite {args.suite} requires --env-file"}, ensure_ascii=False))
        return 2
    supported_layers = {"unit", "integration", "smoke_fast", "coldstart_smoke"}
    requested_layers = {item.strip() for item in args.layer.split(",") if item.strip()}
    if requested_layers and requested_layers != {"all"} and not requested_layers <= supported_layers:
        print(json.dumps({"ok": False, "error": f"unknown test layer: {sorted(requested_layers - supported_layers)}"}, ensure_ascii=False))
        return 2
    if args.shard:
        try:
            _parse_shard(args.shard)
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
            return 2
        if args.workers not in (None, 1):
            print(json.dumps({"ok": False, "error": "--shard and --workers > 1 cannot be combined"}, ensure_ascii=False))
            return 2

    sys.path.insert(0, str(ROOT))
    from scripts.test_env import load_env_file, validate_env
    from scripts.test_resources import (
        ExclusiveLock,
        ResourceError,
        docker_project_name,
        resolve_workers,
        test_run_id,
    )

    child_env = os.environ.copy()
    # Unit tests exercise single-user routes; auth-default tests set env explicitly.
    child_env["SCIPAL_AUTH_REQUIRED"] = "0"
    child_env["PYTHONIOENCODING"] = "utf-8"
    if args.env_file:
        child_env.update(load_env_file(args.env_file))
    if args.require_test_db:
        errors = validate_env(child_env)
        if errors:
            print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2))
            return 2
    if args.suite in ENV_SUITES:
        from scripts.test_database import TestDatabaseError, TestDatabaseProvisioner, validate_isolated_env

        errors = validate_isolated_env(child_env)
        if errors:
            print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2))
            return 2
    else:
        TestDatabaseError = TestDatabaseProvisioner = None
    child_env.setdefault("SCIPAL_TEST_RUN_ID", test_run_id())
    child_env.setdefault("SCIPAL_TEST_DOCKER_PROJECT", docker_project_name())
    requested_workers = args.workers
    try:
        args.workers = resolve_workers(args.workers, args.suite, child_env)
    except ResourceError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2

    lock_path = Path(args.lock_path) if args.lock_path else ROOT / "artifacts" / "test-run.lock"
    lock = None
    if args.lock:
        lock = ExclusiveLock(lock_path)
        try:
            lock.acquire()
        except ResourceError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
            return 3
    started = time.perf_counter()
    provisioner = None
    cleanup_error = ""
    try:
        if args.shard:
            index, total = _parse_shard(args.shard)
            shards = [(index, total)]
        else:
            shards = [(index, args.workers) for index in range(1, args.workers + 1)]
        worker_envs = {index: child_env for index, _total in shards}
        if args.suite in ENV_SUITES:
            try:
                provisioner = TestDatabaseProvisioner(child_env)
                for index, _total in shards:
                    worker_envs[index] = provisioner.prepare(child_env["SCIPAL_TEST_RUN_ID"], index)
            except TestDatabaseError as exc:
                print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
                return 2
        worker_results: list[dict] = []
        with tempfile.TemporaryDirectory(prefix="scipal-tests-") as tmp:
            result_paths = {
                index: Path(tmp) / f"worker-{index}.json"
                for index, _total in shards
            }
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures = [
                    pool.submit(
                        _run_worker,
                        index,
                        total,
                        args,
                        result_paths[index],
                        worker_envs[index],
                    )
                    for index, total in shards
                ]
                for future in concurrent.futures.as_completed(futures):
                    worker_results.append(future.result())
            worker_results.sort(key=lambda item: item["index"])
            merged_tests: list[dict] = []
            tests_run = 0
            tests_skipped = 0
            failures = 0
            errors = 0
            any_timeout = False
            worker_details = []
            log_parts: list[str] = []
            for item in worker_results:
                any_timeout = any_timeout or bool(item["timed_out"])
                if args.results:
                    sys.stdout.write(item["stdout"])
                    sys.stderr.write(item["stderr"])
                if args.log:
                    log_parts.append(
                        f"\n===== worker {item['index']}/{item['total']} "
                        f"exit={item['exit_code']} timeout={item['timed_out']} =====\n"
                    )
                    log_parts.append(item["stdout"])
                    log_parts.append(item["stderr"])
                data = {"tests": [], "tests_run": 0, "tests_skipped": 0, "failures": 0, "errors": 0}
                path = Path(item["result_path"])
                if path.is_file():
                    data = json.loads(path.read_text(encoding="utf-8"))
                    merged_tests.extend(data.get("tests") or [])
                tests_run += int(data.get("tests_run") or 0)
                tests_skipped += int(data.get("tests_skipped") or 0)
                failures += int(data.get("failures") or 0)
                errors += int(data.get("errors") or 0)
                worker_details.append({
                    "index": item["index"],
                    "total": item["total"],
                    "exit_code": item["exit_code"],
                    "timed_out": item["timed_out"],
                    "duration_seconds": item["duration_seconds"],
                    "tests_run": int(data.get("tests_run") or 0),
                    "tests_skipped": int(data.get("tests_skipped") or 0),
                })
            if args.log:
                log_path = ROOT / args.log
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("".join(log_parts), encoding="utf-8")
        if provisioner is not None:
            try:
                provisioner.cleanup()
            except TestDatabaseError as exc:
                cleanup_error = str(exc)
            finally:
                provisioner = None
        if cleanup_error:
            print(json.dumps({"ok": False, "error": cleanup_error}, ensure_ascii=False))
        merged_tests.sort(key=lambda item: item["id"])
        elapsed = round(time.perf_counter() - started, 3)
        code = 0 if all(item["exit_code"] == 0 for item in worker_results) and not any_timeout else 1
        if cleanup_error:
            code = 1
        if code == 0 and tests_run == 0:
            print(json.dumps({"ok": False, "error": f"no tests selected for suite={args.suite}"}, ensure_ascii=False))
            code = 2
        durations = {
            "duration_seconds": elapsed,
            "status": "pass" if code == 0 else "fail",
            "pattern": args.pattern,
            "suite": args.suite,
            "layer": args.layer,
            "require_test_db": bool(args.require_test_db),
            "workers_requested": requested_workers,
            "workers": args.workers,
            "shard": args.shard or (f"1/1" if args.workers == 1 else f"1-{args.workers}/{args.workers}"),
            "exit_code": code,
            "tests_run": tests_run,
            "tests_skipped": tests_skipped,
            "failures": failures,
            "errors": errors,
            "commit": _git("rev-parse", "HEAD"),
            "tree": _git("rev-parse", "HEAD^{tree}"),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "cpu_count": os.cpu_count(),
            },
            "log_file": args.log or "",
            "workers_detail": worker_details,
        }
        output = ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(durations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.results:
            results = ROOT / args.results
            results.parent.mkdir(parents=True, exist_ok=True)
            results.write_text(
                json.dumps(
                    {
                        "tests": merged_tests,
                        "commit": durations["commit"],
                        "tree": durations["tree"],
                        "suite": args.suite,
                        "layer": args.layer,
                        "workers": args.workers,
                        "duration_seconds": elapsed,
                        "generated_at": durations["generated_at"],
                    },
                    ensure_ascii=False,
                    indent=2,
                ) + "\n",
                encoding="utf-8",
            )
        print(f"TEST_DURATION seconds={elapsed} status={'pass' if code == 0 else 'fail'} output={output}")
        return code
    finally:
        if lock is not None:
            lock.release()
        if provisioner is not None:
            try:
                provisioner.cleanup()
            except TestDatabaseError as exc:
                print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
