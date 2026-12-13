"""Append-only review metrics for threshold calibration."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

_LOCK = threading.Lock()


def metrics_path() -> Path:
    return Path(os.environ.get("SCIPAL_REVIEW_METRICS_PATH", "artifacts/review-metrics.jsonl"))


def record(topic: str, stats: dict, decision: str, reasons: list[str], snapshot: str = "") -> None:
    """Best-effort JSONL append; never breaks review generation."""
    try:
        path = metrics_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "ts": time.time(),
            "topic": topic,
            "decision": decision,
            "reasons": reasons,
            "corpus_snapshot": snapshot,
            "stats": stats,
        }
        line = json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
        with _LOCK:
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
    except Exception:  # noqa: BLE001 - metrics are optional
        return
