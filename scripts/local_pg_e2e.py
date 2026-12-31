#!/usr/bin/env python3
# sql_guard: allow-file
"""Run the PostgreSQL code/memory E2E tests in an ephemeral PG16 container."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.test_resources import docker_container_name, docker_project_name, free_tcp_port
DEFAULT_MIGRATIONS = (
    "089_harness_schema.sql",
    "081_audit_events.sql",
    "097_audit_events_chain.sql",
    "109_bio_tool_registry.sql",
    "112_nextflow_image_lock.sql",
    "116_bio_code_workspaces.sql",
    "117_bio_tool_releases.sql",
    "122_bio_tool_contracts.sql",
    "136_audit_events_v2.sql",
    "137_human_approvals.sql",
    "138_code_derivation_parameter_digests.sql",
    "139_tool_release_parameter_digests.sql",
    "140_tool_release_gate_results.sql",
    "141_code_environment_evidence_digests.sql",
    "142_parameter_memory.sql",
    "143_human_approval_signature.sql",
    "144_human_approval_revocation_reason.sql",
    "149_audit_chain_sequence.sql",
    "150_code_materializations.sql",
  )
DEFAULT_TESTS = (
    "tests.test_harness_real_pg",
    "tests.test_bioagent_real_service_e2e_pg",
    "tests.test_code_capability_e2e_pg",
    "tests.test_code_materializations_pg",
    "tests.test_parameter_memory_e2e_pg",
)
AUDIT_CORRELATION_SQL = (
    "ALTER TABLE public.audit_events "
    "ADD COLUMN IF NOT EXISTS run_id text NOT NULL DEFAULT '', "
    "ADD COLUMN IF NOT EXISTS plugin_id text NOT NULL DEFAULT '', "
    "ADD COLUMN IF NOT EXISTS correlation_id text NOT NULL DEFAULT ''",
    "CREATE INDEX IF NOT EXISTS audit_events_correlation_idx "
    "ON public.audit_events (workspace_id, correlation_id)",
)


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args], cwd=ROOT, text=True, capture_output=True,
        encoding="utf-8", errors="replace",
    )


def _require(proc: subprocess.CompletedProcess[str], label: str) -> None:
    if proc.returncode != 0:
        raise RuntimeError(
            f"{label} failed ({proc.returncode}): "
            f"{(proc.stdout + proc.stderr)[-1200:]}"
        )


def _wait_for_postgres(container: str, attempts: int = 30) -> None:
    for _ in range(attempts):
        proc = _docker("exec", container, "pg_isready", "-h", "127.0.0.1", "-U", "postgres")
        if proc.returncode == 0:
            return
        time.sleep(2)
    raise RuntimeError("PostgreSQL did not become ready")


def _dsn(port: int, database: str) -> str:
    return f"postgresql://postgres:e2e@127.0.0.1:{port}/{database}"


def _bootstrap(dsn: str, container: str, port: int) -> None:
    with psycopg.connect(_dsn(port, "postgres"), autocommit=True) as pg:
        for role in ("scipal_core_app", "scipal_core_reader"):
            pg.execute(
                f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles "
                f"WHERE rolname='{role}') THEN CREATE ROLE {role} "
                f"LOGIN PASSWORD 'e2e'; END IF; END $$;"
            )
    _require(
        _docker(
            "exec", container, "psql", "-U", "postgres", "-d", "scipal_test_core",
            "-v", "ON_ERROR_STOP=1", "-q", "-f", "/sql/scipal_core_schema.sql",
        ),
        "base schema",
    )
    for name in DEFAULT_MIGRATIONS:
        proc = subprocess.run(
            [
                sys.executable, "scripts/apply_pg_migration.py",
                "--sql", str(Path("deploy") / "sql" / name),
                "--pg-dsn", dsn, "--apply",
            ],
            cwd=ROOT, text=True, capture_output=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"migration {name} failed: {(proc.stdout + proc.stderr)[-1000:]}"
            )
    with psycopg.connect(dsn, autocommit=True) as pg:
        for statement in AUDIT_CORRELATION_SQL:
            pg.execute(statement)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--container",
        default=os.environ.get("SCIPAL_TEST_POSTGRES_CONTAINER") or docker_container_name("local-pg-e2e"),
    )
    parser.add_argument("--image", default="pgvector/pgvector:pg16")
    parser.add_argument("--port", type=int, default=int(os.environ.get("SCIPAL_TEST_POSTGRES_PORT", "0") or 0))
    parser.add_argument(
        "--tests", default=",".join(DEFAULT_TESTS),
        help="comma-separated unittest targets",
    )
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)
    tests = [item.strip() for item in args.tests.split(",") if item.strip()]
    args.port = args.port or free_tcp_port()
    dsn = _dsn(args.port, "scipal_test_core")

    _docker("rm", "-f", args.container)
    created = False
    try:
        proc = _docker(
            "run", "--rm", "-d", "--name", args.container,
            "--label", f"scipal.test.project={docker_project_name()}",
            "-e", "POSTGRES_PASSWORD=e2e",
            "-e", "POSTGRES_DB=scipal_test_core",
            "-p", f"{args.port}:5432", args.image,
        )
        _require(proc, "docker run")
        created = True
        _wait_for_postgres(args.container)
        _require(_docker("cp", "deploy/sql", f"{args.container}:/sql"), "copy sql")
        _bootstrap(dsn, args.container, args.port)
        env = {
            "SCIPAL_CORE_DSN": dsn,
            "SCIPAL_PG_DSN": dsn,
            "PYTHONUTF8": "1",
            "SCIPAL_AUTH_REQUIRED": "0",
        }
        result = subprocess.run(
            [sys.executable, "-m", "unittest", *tests, "-v"],
            cwd=ROOT, env={**os.environ, **env},
        )
        return result.returncode
    finally:
        if created and not args.keep:
            _docker("rm", "-f", args.container)


if __name__ == "__main__":
    raise SystemExit(main())
