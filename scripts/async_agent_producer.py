"""Run pending reference agents and submit durable async results.

This is a local producer bridge, not a second queue. It reads pending rows in
agent_async_jobs and submits agent_async_result actions through the existing
agent task API.

Examples:
  python scripts/async_agent_producer.py --once --dry-run
  python scripts/async_agent_producer.py --once
  python scripts/async_agent_producer.py --loop --interval 30
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.agents.builtin import build_agent_registry  # noqa: E402
from services.db.pg_pool import core_connection  # noqa: E402


def pending_jobs(limit: int = 100) -> list[dict[str, Any]]:
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT j.job_id,j.task_id,j.agent_id,t.run_id,t.input_json "
            "FROM agent_async_jobs j JOIN agent_tasks t ON t.task_id=j.task_id "
            "WHERE j.status='pending' ORDER BY j.created_at LIMIT %s",
            (max(1, min(limit, 500)),),
        ).fetchall()
    return [dict(row) for row in rows]


def idempotency_key(job_id: str) -> str:
    return f"async_result:{job_id}"


def build_result(
    row: dict[str, Any],
    *,
    registry: Any = None,
) -> dict[str, Any]:
    agent_id = str(row.get("agent_id") or "")
    registry = registry or build_agent_registry()
    agent = registry.get(agent_id)
    if agent is None:
        raise ValueError(f"unknown async producer agent: {agent_id}")
    payload = row.get("input_json") or {}
    if isinstance(payload, str):
        payload = json.loads(payload)
    if not isinstance(payload, dict):
        payload = {}
    task = payload.get("task") or payload.get("input") or {}
    if not isinstance(task, dict):
        task = {}
    task = dict(task)
    task.setdefault("run_id", str(row.get("run_id") or row.get("task_id") or ""))
    result = agent.execute(task)
    return asdict(result)


def create_result_task(
    row: dict[str, Any],
    result: dict[str, Any],
    *,
    base_url: str,
    token: str,
) -> dict[str, Any]:
    job_id = str(row["job_id"])
    payload = {
        "mode": "research",
        "type": "agent_async_result",
        "idempotency_key": idempotency_key(job_id),
        "input": {
            "job_id": job_id,
            "target_task_id": str(row["task_id"]),
            "result": result,
        },
    }
    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/agent-tasks",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-SCIPAL-Internal-Token": token,
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def run_once(
    *,
    base_url: str,
    token: str,
    limit: int,
    dry_run: bool,
    agent_registry: Any = None,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for row in pending_jobs(limit):
        job_id = str(row.get("job_id") or "")
        task_id = str(row.get("task_id") or "")
        try:
            result = build_result(row, registry=agent_registry)
            if dry_run:
                results.append({
                    "job_id": job_id,
                    "task_id": task_id,
                    "agent_id": row.get("agent_id"),
                    "result_agent_id": result.get("agent_id"),
                    "dry_run": True,
                })
                continue
            created = create_result_task(
                row, result, base_url=base_url, token=token,
            )
            results.append({
                "job_id": job_id,
                "task_id": task_id,
                "result_task_id": created.get("task_id"),
                "status": created.get("status"),
            })
        except Exception as exc:  # noqa: BLE001 - one job must not block others
            results.append({
                "job_id": job_id,
                "task_id": task_id,
                "error": f"{type(exc).__name__}: {exc}"[:300],
            })
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--base-url", default=os.environ.get("SCIPAL_BASE_URL", "http://127.0.0.1:5000"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    token = os.environ.get("SCIPAL_INTERNAL_TOKEN", "").strip()
    if not args.dry_run and not token:
        print(json.dumps({"ok": False, "error": "SCIPAL_INTERNAL_TOKEN required"}))
        return 2

    def tick() -> int:
        results = run_once(
            base_url=args.base_url,
            token=token,
            limit=args.limit,
            dry_run=args.dry_run,
        )
        print(json.dumps({
            "ok": all("error" not in item for item in results),
            "results": results,
        }, ensure_ascii=False), flush=True)
        return 0 if all("error" not in item for item in results) else 1

    if args.loop:
        print(f"async agent producer started; interval={max(5, args.interval)}s", flush=True)
        while True:
            try:
                tick()
            except Exception as exc:  # noqa: BLE001
                print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), flush=True)
            time.sleep(max(5, args.interval))
    return tick()


if __name__ == "__main__":
    raise SystemExit(main())
