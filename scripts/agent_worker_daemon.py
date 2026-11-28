#!/usr/bin/env python3
"""Supervised SciPal agent worker.

Windows-friendly: single-instance lock, rotating log, heartbeat, restart loop.
The scheduled task wrapper provides process-level restart on crash/logon.
"""
from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.scheduler.worker import run_once


def _lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+")
    try:
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return handle
    except ImportError:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return handle
    except OSError:
        handle.close()
        return None


def _logger(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("scipal.agent_worker")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(log_path, maxBytes=5_000_000, backupCount=5, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--poll", type=float, default=2.0)
    parser.add_argument("--worker", default="")
    parser.add_argument("--log", default=str(ROOT / "logs" / "agent_worker.log"))
    args = parser.parse_args()
    worker = args.worker or f"{socket.gethostname()}-worker"
    lock_path = ROOT / "logs" / "agent_worker.lock"
    lock = _lock(lock_path)
    if lock is None:
        print("agent worker already running", file=sys.stderr)
        return 1
    log = _logger(Path(args.log))
    heartbeat = ROOT / "logs" / "agent_worker.heartbeat"
    log.info("worker starting: %s", worker)
    try:
        while True:
            try:
                result = run_once(worker)
                if result:
                    log.info("task %s", result)
            except Exception as exc:  # noqa: BLE001
                log.exception("worker loop error: %s", exc)
                time.sleep(5)
            finally:
                heartbeat.write_text(str(time.time()), encoding="utf-8")
            time.sleep(max(0.5, args.poll))
    except KeyboardInterrupt:
        log.info("worker stopped by signal")
        return 0
    finally:
        try:
            lock.close()
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
