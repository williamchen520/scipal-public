"""Durable worker for stepwise Scanpy experiment runs."""
from __future__ import annotations

import argparse
import json
import os
import socket
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from services.db.pg_pool import core_connection
from services.runtime.bio_workflow import resolve_planned_workflow_contract
from services.runtime.scanpy_runner import ScanpyLocalRunner, ScanpyRunCoordinator

ROOT = Path(__file__).resolve().parents[2]
STEP_SCRIPT = ROOT / "scripts" / "scanpy_pbmc3k_step.py"
LEASE_SECONDS = 60
POLL_SECONDS = 2.0


def _json_obj(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except ValueError:
            return {}
    return {}


def _event(pg, run_id: str, kind: str, payload: dict[str, Any], key: str) -> None:
    pg.execute(
        "INSERT INTO experiment_run_events (run_id, kind, payload_json, idempotency_key) "
        "VALUES (%s,%s,%s::jsonb,%s) ON CONFLICT (run_id, idempotency_key) DO NOTHING",
        (run_id, kind, json.dumps(payload, ensure_ascii=False), key),
    )


def _update_run(pg, run_id: str, values: dict[str, Any]) -> None:
    assignments = ", ".join(f"{key}=%s" for key in values)
    pg.execute(
        f"UPDATE experiment_runs SET {assignments}, updated_at=now() WHERE run_id=%s",
        (*values.values(), run_id),
    )


def claim(worker: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        row = pg.execute(
            """
            UPDATE experiment_runs
            SET status='running', claimed_by=%s,
                lease_until=now()+make_interval(secs=>%s), updated_at=now()
            WHERE run_id = (
                SELECT run_id FROM experiment_runs
                WHERE status='queued' AND execution_mode='stepwise'
                  AND (lease_until IS NULL OR lease_until < now())
                ORDER BY created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING *
            """,
            (worker, LEASE_SECONDS),
        ).fetchone()
        pg.commit()
    return dict(row) if row else None


def _finish(
    run_id: str,
    *,
    status: str,
    event: str,
    payload: dict[str, Any],
    error: str = "",
) -> None:
    with core_connection() as pg:
        _update_run(
            pg,
            run_id,
            {
                "status": status,
                "lease_until": None,
                "error_code": None if status != "failed" else "execution_error",
                "error_message": error[:500] if error else None,
                **({"ended_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                   if status in {"completed", "failed", "cancelled"} else {}),
            },
        )
        _event(pg, run_id, event, payload, f"scanpy:{event}:{status}")
        pg.commit()


def run_once(
    worker: str,
    *,
    runner_factory: Callable[[], Any] | None = None,
) -> dict[str, Any] | None:
    row = claim(worker)
    if not row:
        return None
    run_id = str(row["run_id"])
    try:
        planned = _json_obj(row.get("planned_json"))
        data_path = str(planned.get("data_path") or "").strip()
        if not data_path:
            raise ValueError("planned_json.data_path is required")
        workflow_contract = resolve_planned_workflow_contract(
            planned,
            str(row.get("workflow_contract_hash") or ""),
        )
        work_root = Path(
            os.environ.get("SCIPAL_SCANPY_WORK_ROOT")
            or (ROOT / "logs" / "scanpy_runs" / run_id)
        )
        runner = (
            runner_factory()
            if runner_factory
            else ScanpyLocalRunner(
                os.environ.get("SCIPAL_SCANPY_PYTHON", "python"),
                STEP_SCRIPT,
                work_root,
            )
        )
        result = ScanpyRunCoordinator(runner).advance(
            str(row.get("workspace_id") or "ws_default"),
            run_id,
            workflow_contract,
            data_path,
            storage_site_id=str(planned.get("storage_site_id") or ""),
        )
        status = str(result.get("status") or "")
        if status == "completed":
            _finish(
                run_id, status="completed", event="completed",
                payload={"status": "completed"},
            )
            return {"run_id": run_id, "status": "completed"}
        if status == "awaiting_approval":
            _finish(
                run_id, status="waiting_human", event="waiting_human",
                payload={
                    "status": "awaiting_approval",
                    "waiting_for": str(result.get("waiting_for") or ""),
                },
            )
            return {
                "run_id": run_id, "status": "waiting_human",
                "waiting_for": str(result.get("waiting_for") or ""),
            }
        raise RuntimeError(f"unexpected scanpy status: {status}")
    except Exception as exc:  # noqa: BLE001
        _finish(
            run_id, status="failed", event="failed",
            payload={"error": str(exc)[:500]}, error=str(exc),
        )
        return {"run_id": run_id, "status": "failed", "error": str(exc)}


def main(*, once: bool = False, worker: str = "", poll: float = POLL_SECONDS) -> int:
    worker = worker or f"{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
    while True:
        result = run_once(worker)
        if result:
            print(json.dumps(result, ensure_ascii=False), flush=True)
        if once:
            return 0
        if not result:
            time.sleep(max(0.5, poll))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--worker", default="")
    parser.add_argument("--poll", type=float, default=POLL_SECONDS)
    args = parser.parse_args()
    raise SystemExit(main(once=args.once, worker=args.worker, poll=args.poll))
