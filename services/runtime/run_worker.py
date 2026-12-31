"""Durable worker for experiment_runs (P1-2).

The worker leases a queued experiment_runs row, submits/polls a BioRunner, and
persists state plus an idempotent run-event outbox row. Flask request threads
never own this loop.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import time
import uuid
from dataclasses import dataclass
from typing import Any

from services.agents.contracts import ArtifactRef
from services.db.pg_pool import core_connection
from services.experiments.tool_registry import ToolRegistry
from services.runtime.data_policy import validate_run_request
from services.runtime.bio_runner import (
    BioRunnerPort,
    FixtureBioRunner,
    RunRequest,
    RunResult,
)
from services.runtime.bio_incidents import IncidentRegistry, incident_id_for
from services.runtime.operation_worker import requeue_retried_runs, requeue_retried_site_jobs
from services.runtime.parameter_memory import ParameterMemoryRegistry
from services.runtime.tool_releases import require_runnable_tool
from services.scheduler.retry import classify_task_error, failure_error_code, should_retry
from services.runtime.error_taxonomy import classify_exception

MAX_ATTEMPTS = 3
LEASE_SECONDS = 60
POLL_SECONDS = 2.0
RETRY_SECONDS = {1: 5, 2: 30}


logger = logging.getLogger(__name__)


def backoff_seconds(attempts: int) -> int:
    return RETRY_SECONDS.get(attempts, 120)


def _json_obj(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
        except ValueError:
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def build_request(row: dict[str, Any]) -> RunRequest:
    planned = _json_obj(row.get("planned_json"))
    parameters = _json_obj(planned.get("parameters")) if "parameters" in planned else planned
    experiment_id = str(row.get("experiment_id") or row.get("protocol_id") or "").strip()
    refs = tuple(
        ArtifactRef(
            artifact_id=str(item.get("artifact_id") or ""),
            sha256=str(item.get("sha256") or ""),
            media_type=str(item.get("media_type") or ""),
            role=str(item.get("role") or "input"),
        )
        for item in _json_list(row.get("input_artifact_refs"))
        if isinstance(item, dict)
    )
    run_id = str(row.get("run_id") or "").strip()
    return RunRequest(
        run_id=run_id,
        workspace_id=str(row.get("workspace_id") or "ws_default"),
        experiment_id=experiment_id,
        tool_id=str(row.get("tool_id") or ""),
        tool_version=str(row.get("tool_version") or ""),
        engine_ref=str(row.get("engine_ref") or ""),
        image_digest=str(row.get("image_digest") or ""),
        container_image=str(row.get("container_image") or ""),
        parameter_set_id=str(row.get("parameter_set_id") or run_id),
        parameter_version=str(row.get("parameter_version") or "v1"),
        parameters=parameters,
        input_artifact_refs=refs,
        data_class=str(row.get("data_class") or "raw"),
        idempotency_key=str(row.get("idempotency_key") or f"run:{run_id}"),
        correlation_id=str(row.get("correlation_id") or f"run:{run_id}"),
    )


@dataclass(frozen=True)
class WorkerResult:
    run_id: str
    status: str
    runner_job_id: str = ""
    error: str = ""


def _event(pg, run_id: str, kind: str, payload: dict[str, Any], key: str) -> None:
    pg.execute(
        "INSERT INTO experiment_run_events (run_id, kind, payload_json, idempotency_key) "
        "VALUES (%s,%s,%s::jsonb,%s) ON CONFLICT (run_id, idempotency_key) DO NOTHING",
        (run_id, kind, json.dumps(payload, ensure_ascii=False), key),
    )


def _update_run(pg, run_id: str, values: dict[str, Any]) -> None:
    assignments = ", ".join(f"{key}=%s" for key in values)
    pg.execute(
        f"UPDATE experiment_runs SET {assignments}, updated_at=now()::text WHERE run_id=%s",
        (*values.values(), run_id),
    )


def claim(worker: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        row = pg.execute(
            """
            UPDATE experiment_runs
            SET status='running', claimed_by=%s, lease_until=now()+interval '2 seconds',
                attempts=COALESCE(attempts,0)+CASE WHEN runner_job_id IS NULL THEN 1 ELSE 0 END,
                updated_at=now()::text
            WHERE run_id = (
                SELECT run_id FROM experiment_runs
                WHERE (status='queued' OR (status='running' AND runner_job_id IS NOT NULL))
                  AND (lease_until IS NULL OR lease_until < now())
                ORDER BY created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING *
            """,
            (worker,),
        ).fetchone()
        pg.commit()
    return dict(row) if row else None


def complete(run_id: str, result: RunResult) -> None:
    refs = [
        {
            "artifact_id": item.artifact_id,
            "sha256": item.sha256,
            "media_type": item.media_type,
            "role": item.role,
        }
        for item in result.artifact_refs
    ]
    with core_connection() as pg:
        _update_run(
            pg,
            run_id,
            {
                "status": result.status,
                "actual_json": json.dumps(result.actual, ensure_ascii=False),
                "metrics_json": json.dumps(result.metrics, ensure_ascii=False),
                "artifact_refs": json.dumps(refs, ensure_ascii=False),
                "error_code": result.error_code or None,
                "error_message": result.error_message or None,
                "ended_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "lease_until": None,
            },
        )
        _event(pg, run_id, "completed" if result.status == "completed" else result.status,
               {"status": result.status, "error_code": result.error_code},
               f"result:{result.status}")
        pg.commit()
    if result.status == "failed":
        try:
            with core_connection() as pg:
                row = pg.execute("SELECT workspace_id FROM experiment_runs WHERE run_id=%s", (run_id,)).fetchone()
            if row:
                IncidentRegistry().report(str(row["workspace_id"]), "worker", {
                    "run_id": run_id, "phase": "execution", "error_code": result.error_code or "unknown",
                    "message": result.error_message or "", "attempt": 1,
                    "incident_id": incident_id_for(run_id, "", result.error_code or "unknown", 1),
                })
        except Exception:  # noqa: BLE001 - incident audit must not hide run completion
            pass
    try:
        with core_connection() as pg:
            row = pg.execute(
                "SELECT workspace_id,experiment_id,tool_id,tool_version,planned_json,"
                "data_asset_ids,validation_tier,run_id FROM experiment_runs WHERE run_id=%s",
                (run_id,),
            ).fetchone()
        if row:
            record_run_parameter_memory(dict(row), result)
    except Exception:  # noqa: BLE001 - memory must not hide run completion
        logger.warning("failed to record run parameter memory", exc_info=True)


def record_run_parameter_memory(
    row: dict[str, Any],
    result: Any,
    *,
    registry: Any = None,
) -> list[dict[str, Any]]:
    """Record one parameter-level memory entry per persisted run parameter."""
    planned = row.get("planned_json") or {}
    if isinstance(planned, str):
        try:
            planned = json.loads(planned)
        except ValueError:
            planned = {}
    parameters = planned.get("parameters") if isinstance(planned, dict) else {}
    if not isinstance(parameters, dict):
        return []
    dataset_ids = row.get("data_asset_ids") or []
    if isinstance(dataset_ids, str):
        try:
            dataset_ids = json.loads(dataset_ids)
        except ValueError:
            dataset_ids = []
    dataset_id = str(dataset_ids[0]) if isinstance(dataset_ids, list) and dataset_ids else str(
        row.get("experiment_id") or ""
    )
    outcome = (
        "success" if str(getattr(result, "status", "")) == "completed"
        else "failure" if str(getattr(result, "status", "")) == "failed"
        else "unknown"
    )
    evidence_refs = [
        {
            "artifact_id": str(getattr(item, "artifact_id", "")),
            "sha256": str(getattr(item, "sha256", "")),
            "role": str(getattr(item, "role", "output")),
        }
        for item in (getattr(result, "artifact_refs", ()) or ())
    ]
    memory = registry or ParameterMemoryRegistry()
    records = []
    for name, value in sorted(parameters.items()):
        records.append(memory.record(str(row.get("workspace_id") or ""), "run_worker", {
            "tool_id": str(row.get("tool_id") or ""),
            "tool_version": str(row.get("tool_version") or ""),
            "parameter_name": str(name),
            "value": value,
            "dataset_id": dataset_id,
            "evidence_refs": evidence_refs,
            "outcome": outcome,
            "conditions": {
                "run_id": str(row.get("run_id") or ""),
                "experiment_id": str(row.get("experiment_id") or ""),
                "validation_tier": str(row.get("validation_tier") or ""),
            },
        }))
    return records


def retry_or_fail(run_id: str, attempts: int, error: Exception) -> str:
    error_class = classify_task_error(error)
    taxonomy = classify_exception(error)
    if not should_retry(attempts, error_class, MAX_ATTEMPTS):
        status = "failed"
        error_code = failure_error_code(error_class)
        with core_connection() as pg:
            _update_run(
                pg,
                run_id,
                {
                    "status": "failed",
                    "error_code": error_code,
                    "error_message": str(error)[:500],
                    "lease_until": None,
                },
            )
            _event(
                pg, run_id, "failed",
                {
                    "error": str(error)[:500],
                    "error_class": error_class,
                    "error_category": taxonomy.category,
                    "recovery_action": taxonomy.recovery_action,
                },
                f"worker_fail:{attempts}",
            )
            pg.commit()
            try:
                with core_connection() as pg:
                    row = pg.execute("SELECT workspace_id FROM experiment_runs WHERE run_id=%s", (run_id,)).fetchone()
                if row:
                    IncidentRegistry().report(str(row["workspace_id"]), "worker", {
                        "run_id": run_id, "phase": "execution", "error_code": error_code,
                        "message": str(error)[:1000], "attempt": attempts,
                        "incident_id": incident_id_for(run_id, "", error_code, attempts),
                    })
            except Exception:  # noqa: BLE001
                pass
        return status
    with core_connection() as pg:
        _update_run(
            pg,
            run_id,
            {
                "status": "queued",
                "error_code": "retry",
                "error_message": str(error)[:500],
                "lease_until": None,
            },
        )
        pg.execute(
            "UPDATE experiment_runs SET lease_until=now()+make_interval(secs=>%s) WHERE run_id=%s",
            (backoff_seconds(attempts), run_id),
        )
        _event(
            pg, run_id, "retry",
            {
                "error": str(error)[:500],
                "error_class": error_class,
                "error_category": taxonomy.category,
                "recovery_action": taxonomy.recovery_action,
            },
            f"worker_retry:{attempts}",
        )
        pg.commit()
    return "queued"


def run_once(worker: str, runner: BioRunnerPort) -> WorkerResult | None:
    requeue_retried_site_jobs()
    if str(getattr(runner, "kind", "")) == "hpc":
        requeue_retried_runs()
    row = claim(worker)
    if not row:
        return None
    run_id = str(row["run_id"])
    attempts = int(row.get("attempts") or 1)
    try:
        job_id = str(row.get("runner_job_id") or "").strip()
        if not job_id:
            request = build_request(row)
            tool = ToolRegistry().get(request.workspace_id, request.tool_id, request.tool_version)
            # Enforce the release gate at the execution boundary too: a queued
            # run created before an upgrade, or written outside create_bio_run,
            # must not execute a legacy/rejected tool.
            require_runnable_tool(tool or {})
            validate_run_request(request, tool)
            receipt = runner.submit(request)
            job_id = receipt.runner_job_id
            with core_connection() as pg:
                _update_run(pg, run_id, {
                    "runner_job_id": job_id,
                    "runner_kind": getattr(runner, "kind", type(runner).__name__),
                    "status": receipt.status,
                    "lease_until": None,
                })
                pg.execute(
                    "UPDATE experiment_runs SET lease_until=now()+make_interval(secs=>2) WHERE run_id=%s",
                    (run_id,),
                )
                _event(pg, run_id, "submitted", {"runner_job_id": job_id, "status": receipt.status},
                       f"submit:{job_id}")
                pg.commit()
            return WorkerResult(run_id=run_id, status=receipt.status, runner_job_id=job_id)

        status = runner.status(job_id)
        if status.status in {"completed", "failed", "cancelled"}:
            result = runner.collect(job_id)
            complete(run_id, result)
            return WorkerResult(run_id=run_id, status=result.status, runner_job_id=job_id)
        with core_connection() as pg:
            _update_run(pg, run_id, {
                "status": status.status,
                "lease_until": None,
            })
            if status.status not in {"paused", "waiting_human"}:
                pg.execute(
                    "UPDATE experiment_runs SET lease_until=now()+make_interval(secs=>2) WHERE run_id=%s",
                    (run_id,),
                )
            _event(pg, run_id, "runner_status", {"runner_job_id": job_id, "status": status.status},
                   f"status:{job_id}:{status.status}")
            pg.commit()
        return WorkerResult(run_id=run_id, status=status.status, runner_job_id=job_id)
    except Exception as exc:  # noqa: BLE001
        status = retry_or_fail(run_id, attempts, exc)
        return WorkerResult(run_id=run_id, status=status, error=str(exc))


def configured_runner() -> BioRunnerPort:
    name = os.environ.get("SCIPAL_BIO_RUNNER", "").strip().lower()
    if name == "fixture":
        return FixtureBioRunner(auto_complete=True)
    if name == "nextflow":
        from services.runtime.nextflow_runner import NextflowBioRunner, NextflowConfig
        return NextflowBioRunner(NextflowConfig(
            job_root=os.environ.get("SCIPAL_BIO_RUNNER_ROOT", "data/bio-jobs"),
            nextflow_bin=os.environ.get("SCIPAL_BIO_NEXTFLOW_BIN", "nextflow"),
            work_dir=os.environ.get("SCIPAL_BIO_WORK_DIR", ""),
        ))
    if name == "hpc":
        from services.runtime.hpc_runner import (
            HpcBioRunner,
            HpcConfig,
            SlurmScheduler,
            TesScheduler,
        )
        from services.runtime.operations import OperationRegistry

        scheduler_name = os.environ.get("SCIPAL_HPC_SCHEDULER", "slurm").strip().lower()
        if scheduler_name == "slurm":
            scheduler = SlurmScheduler(
                sbatch_bin=os.environ.get("SCIPAL_HPC_SBATCH_BIN", "sbatch"),
                squeue_bin=os.environ.get("SCIPAL_HPC_SQUEUE_BIN", "squeue"),
                sacct_bin=os.environ.get("SCIPAL_HPC_SACCT_BIN", "sacct"),
                scancel_bin=os.environ.get("SCIPAL_HPC_SCANCEL_BIN", "scancel"),
            )
        elif scheduler_name == "tes":
            tes_url = os.environ.get("SCIPAL_HPC_TES_URL", "").strip()
            if not tes_url:
                raise RuntimeError("SCIPAL_HPC_TES_URL is required for SCIPAL_HPC_SCHEDULER=tes")
            scheduler = TesScheduler(
                tes_url, token=os.environ.get("SCIPAL_HPC_TES_TOKEN", "")
            )
        else:
            raise RuntimeError("SCIPAL_HPC_SCHEDULER must be 'slurm' or 'tes'")
        return HpcBioRunner(HpcConfig(
            job_root=(
                os.environ.get("SCIPAL_HPC_JOB_ROOT")
                or os.environ.get("SCIPAL_BIO_RUNNER_ROOT", "data/bio-jobs")
            ),
            scheduler=scheduler,
            nextflow_bin=os.environ.get("SCIPAL_BIO_NEXTFLOW_BIN", "nextflow"),
            work_dir=os.environ.get("SCIPAL_BIO_WORK_DIR", ""),
            operations=OperationRegistry(),
            actor=os.environ.get("SCIPAL_HPC_ACTOR", "hpc-runner"),
        ))
    raise RuntimeError("SCIPAL_BIO_RUNNER must be 'fixture', 'nextflow', or 'hpc'")


def main(*, once: bool = False, worker: str = "", poll: float = POLL_SECONDS) -> int:
    worker = worker or f"{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
    runner = configured_runner()
    while True:
        result = run_once(worker, runner)
        if once:
            return 0
        if result is None:
            time.sleep(max(0.5, poll))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main(once=args.once))
