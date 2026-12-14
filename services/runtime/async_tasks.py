"""Bounded background executor for async HTTP routes (DOS-08)."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from typing import Callable


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


MAX_WORKERS = _int_env("SCIPAL_ASYNC_MAX_WORKERS", 4)
MAX_QUEUE = _int_env("SCIPAL_ASYNC_MAX_QUEUE", 8)

_EXECUTOR = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="scipal-async")
_SLOTS = BoundedSemaphore(MAX_WORKERS + MAX_QUEUE)


class AsyncCapacityError(RuntimeError):
    """Raised when the bounded async queue is full."""


def submit_background(fn: Callable[[], None]) -> None:
    if not _SLOTS.acquire(blocking=False):
        raise AsyncCapacityError("async queue is full")

    def run() -> None:
        try:
            fn()
        finally:
            _SLOTS.release()

    try:
        _EXECUTOR.submit(run)
    except Exception:
        _SLOTS.release()
        raise
