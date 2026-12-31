"""Optional latency-budget hooks for Harness operations.

Budgets are opt-in environment configuration; no production SLO is claimed
until real measurements are collected.
"""
from __future__ import annotations

import os

OPERATIONS = ("run", "submit", "get_run", "get_trace", "replay", "compare")


def budget_ms(operation: str) -> float | None:
    key = f"SCIPAL_HARNESS_LATENCY_BUDGET_{operation.upper()}_MS"
    raw = os.environ.get(key, "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value >= 0 else None


def budget_exceeded(operation: str, elapsed_ms: float) -> bool:
    budget = budget_ms(operation)
    return budget is not None and elapsed_ms > budget
