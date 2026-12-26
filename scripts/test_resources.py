#!/usr/bin/env python3
"""T3 test resource policy: worker budgets, exclusive locks, and Docker names."""

from __future__ import annotations

import os
import re
import socket
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GPU_SERIAL_SUITES = frozenset({"perf-eval"})
DEFAULT_WORKER_MEMORY_MB = 1024
MAX_CPU_WORKERS = 4


class ResourceError(RuntimeError):
    pass


def _env_int(env: dict[str, str], key: str, default: int) -> int:
    raw = str(env.get(key, "") or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ResourceError(f"{key} must be an integer") from exc


def worker_cap(suite: str = "unit", env: dict[str, str] | None = None) -> int:
    values = os.environ if env is None else env
    cpu_count = os.cpu_count() or 1
    cap = min(MAX_CPU_WORKERS, max(1, cpu_count // 2))
    if suite in GPU_SERIAL_SUITES:
        cap = min(cap, 1)
    budget = str(values.get("SCIPAL_TEST_MEMORY_BUDGET_MB", "") or "").strip()
    if budget:
        try:
            budget_mb = int(budget)
        except ValueError as exc:
            raise ResourceError("SCIPAL_TEST_MEMORY_BUDGET_MB must be an integer") from exc
        per_worker = _env_int(values, "SCIPAL_TEST_WORKER_MEMORY_MB", DEFAULT_WORKER_MEMORY_MB)
        if per_worker < 1:
            raise ResourceError("SCIPAL_TEST_WORKER_MEMORY_MB must be >= 1")
        cap = min(cap, max(1, budget_mb // per_worker))
    return max(1, cap)


def resolve_workers(
    requested: int | None,
    suite: str = "unit",
    env: dict[str, str] | None = None,
) -> int:
    values = os.environ if env is None else env
    configured = _env_int(values, "SCIPAL_TEST_WORKERS", 1)
    value = configured if requested is None else requested
    cap = worker_cap(suite, values)
    if value < 1:
        raise ResourceError("workers must be >= 1")
    if value > cap:
        raise ResourceError(f"workers={value} exceeds resource cap={cap} for suite={suite}")
    return value


def test_run_id() -> str:
    return str(os.environ.get("SCIPAL_TEST_RUN_ID") or f"{os.getpid()}-{uuid.uuid4().hex[:8]}")


def _safe_name(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_.-]+", "-", value).strip("-")
    return cleaned[:80] or "scipal-test"


def docker_project_name(prefix: str = "scipal-test") -> str:
    configured = str(os.environ.get("SCIPAL_TEST_DOCKER_PROJECT", "") or "").strip()
    return _safe_name(configured or f"{prefix}-{test_run_id()}")


def docker_container_name(prefix: str = "scipal-test") -> str:
    configured = str(os.environ.get("SCIPAL_TEST_DOCKER_CONTAINER", "") or "").strip()
    return _safe_name(configured or f"{prefix}-{test_run_id()}-{uuid.uuid4().hex[:4]}")


def free_tcp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class ExclusiveLock:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.held = False

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as exc:
            detail = ""
            try:
                detail = self.path.read_text(encoding="utf-8").strip().replace("\n", "; ")
            except OSError:
                pass
            raise ResourceError(
                f"lock already held: {self.path}" + (f" ({detail})" if detail else "")
            ) from exc
        os.write(fd, f"pid={os.getpid()}\ncreated_at={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n".encode("ascii"))
        os.close(fd)
        self.held = True

    def release(self) -> None:
        if not self.held:
            return
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        self.held = False

    def __enter__(self) -> "ExclusiveLock":
        self.acquire()
        return self

    def __exit__(self, *_exc) -> None:
        self.release()
