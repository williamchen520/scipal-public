"""Global concurrency gate for synchronous LLM calls (DOS-02)."""

from __future__ import annotations

import os
from contextlib import contextmanager
from threading import BoundedSemaphore


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


MAX_CONCURRENT = _int_env("SCIPAL_LLM_MAX_CONCURRENT", 2)
ACQUIRE_TIMEOUT = float(os.environ.get("SCIPAL_LLM_GATE_TIMEOUT_SECONDS", "5"))
_SLOTS = BoundedSemaphore(MAX_CONCURRENT)


class LLMBusy(RuntimeError):
    """Raised when all LLM slots are occupied; callers should return 429."""


@contextmanager
def llm_slot():
    if not _SLOTS.acquire(timeout=ACQUIRE_TIMEOUT):
        raise LLMBusy("LLM concurrency limit reached")
    try:
        yield
    finally:
        _SLOTS.release()
