#!/usr/bin/env python3
# sql_guard: allow-file
"""Bootstrap a disposable PG16 with all migrations and run env-pg."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.test_resources import (  # noqa: E402
    docker_container_name,
    docker_project_name,
    free_tcp_port,
)

BASE_SCHEMA_FILES = (
    "scipal_core_schema.sql",
    "scipal_corpus_schema.sql",
    "scipal_auth_schema.sql",
)
BASE_SCHEMAS = {Path(filename).stem for filename in BASE_SCHEMA_FILES}
REORDER_BEFORE = {
    "090_claim_status_check": "083_claims_schema_move",
}
BM25_FIXTURE = ROOT / "tests" / "fixtures" / "retriever" / "paragraphs_fts.db"
ROLES = (
    "scipal",
    "scipal_core_app",
    "scipal_core_reader",
    "scipal_artifacts_app",
    "scipal_main_reader",
    "scipal_tenant_writer",
    "scipal_ingest",
    "scipal_admin",
    "scipal_corpus_reader",
    "scipal_corpus_writer",
)


def replay_migrations(items: list[dict]) -> list[dict]:
    """Return non-base migrations in the replay order needed by fresh DBs."""
    by_version = {item["version"]: item for item in items}
    ordered = [
        item for item in items
        if item["version"] not in BASE_SCHEMAS
        and item["version"] not in REORDER_BEFORE
    ]
    for version, before in REORDER_BEFORE.items():
        item = by_version.get(version)
        if item is None:
            continue
        target = next(
            index for index, candidate in enumerate(ordered)
            if candidate["version"] == before
        )
        ordered.insert(target, item)
    return ordered


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def _require(proc: subprocess.CompletedProcess[str], label: str) -> None:
    if proc.returncode != 0:
        raise RuntimeError(
            f"{label} failed ({proc.returncode}): "
            f"{(proc.stdout + proc.stderr)[-1200:]}"
        )


def _dsn(port: int, database: str) -> str:
    return f"postgresql://postgres:e2e@127.0.0.1:{port}/{database}"


def _wait_for_postgres(container: str, attempts: int = 40) -> None:
    for _ in range(attempts):
        proc = _docker(
            "exec", container, "pg_isready", "-h", "127.0.0.1", "-U", "postgres",
        )
        if proc.returncode == 0:
            return
        time.sleep(2)
    raise RuntimeError("PostgreSQL did not become ready")


def _apply_base(container: str) -> None:
    _require(_docker("cp", "deploy/sql", f"{container}:/sql"), "copy sql")
    for filename in BASE_SCHEMA_FILES:
        _require(
            _docker(
                "exec", container, "psql", "-U", "postgres",
                "-d", "scipal_test_core", "-v", "ON_ERROR_STOP=1", "-q",
                "-f", f"/sql/{filename}",
            ),
            f"base schema {filename}",
        )


def _apply_migrations(port: int) -> None:
    lock = json.loads(
        (ROOT / "deploy" / "migrations.lock.json").read_text(encoding="utf-8")
    )
    for item in replay_migrations(lock["migrations"]):
        proc = subprocess.run(
            [
                sys.executable,
                "scripts/apply_pg_migration.py",
                "--sql", str(ROOT / item["file"]),
                "--pg-dsn", _dsn(port, "scipal_test_core"),
                "--apply",
                "--allow-destructive",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"migration {item['version']} failed: "
                f"{(proc.stdout + proc.stderr)[-1500:]}"
            )


def _seed_corpus(port: int) -> None:
    rows = []
    for filename in (
        "s1_internal_questions.jsonl",
        "s1_internal_questions.v1.1.jsonl",
    ):
        path = ROOT / "eval" / filename
        rows.extend(
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line
        )
    papers: dict[str, str] = {}
    sentences: dict[str, str] = {}
    for row in rows:
        paper_id = row["gold_paper_id"]
        papers.setdefault(paper_id, f"fixture paper for {paper_id}")
        for sentence_id in [
            *(row.get("gold_sentence_ids") or []),
            *(row.get("acceptable_sentence_ids") or []),
        ]:
            sentences[sentence_id] = paper_id
    with psycopg.connect(_dsn(port, "scipal_test_core")) as conn:
        for paper_id, title in papers.items():
            conn.execute(
                "INSERT INTO public.papers(paper_id, filename, title) "
                "VALUES (%s,%s,%s) ON CONFLICT (paper_id) DO NOTHING",
                (paper_id, f"{paper_id}.pdf", title),
            )
        for sequence, (sentence_id, paper_id) in enumerate(sentences.items()):
            conn.execute(
                "INSERT INTO public.sentences"
                "(sentence_id, para_id, paper_id, text, sequence) "
                "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (sentence_id) DO NOTHING",
                (
                    sentence_id,
                    f"{paper_id}_para_00000",
                    paper_id,
                    f"fixture sentence {sentence_id}",
                    sequence,
                ),
            )
        conn.commit()

def _clone_corpus(port: int) -> None:
    with psycopg.connect(_dsn(port, "postgres"), autocommit=True) as pg:
        pg.execute("DROP DATABASE IF EXISTS scipal_test_corpus")
        pg.execute("CREATE DATABASE scipal_test_corpus TEMPLATE scipal_test_core")


def _write_env(port: int, sqlite_path: Path, path: Path) -> None:
    core = _dsn(port, "scipal_test_core")
    corpus = _dsn(port, "scipal_test_corpus")
    values = {
        "SCIPAL_PG_DSN": core,
        "SCIPAL_CORE_DSN": core,
        "SCIPAL_AUTH_DSN": core,
        "SCIPAL_PG_CORPUS_DSN": corpus,
        "SCIPAL_PG_MAIN_READ_DSN": corpus,
        "SCIPAL_PG_OWNER_DSN": corpus,
        "SCIPAL_PG_INGEST_DSN": corpus,
        "SCIPAL_PG_TENANT_WRITE_DSN": core,
        "SCIPAL_CORE_READ_DSN": core,
        "SCIPAL_HARNESS_DSN": core,
        "SCIPAL_TEST_ADMIN_DSN": _dsn(port, "postgres"),
        "SCIPAL_PROPOSAL_TEST_DB": "postgres",
        "SCIPAL_DB": str(sqlite_path),
        "SCIPAL_CLAIM_WRITE_BACKEND": "postgres",
        "SCIPAL_TENANT_PILOT": "claims",
        "SCIPAL_AUTH_REQUIRED": "0",
    }
    path.write_text(
        "\n".join(f"{key}={value}" for key, value in values.items()) + "\n",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--container",
        default=os.environ.get("SCIPAL_TEST_POSTGRES_CONTAINER")
        or docker_container_name("local-env-pg"),
    )
    parser.add_argument("--image", default="pgvector/pgvector:pg16")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("SCIPAL_TEST_POSTGRES_PORT", "0") or 0),
    )
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)
    args.port = args.port or free_tcp_port()

    _docker("rm", "-f", args.container)
    created = False
    try:
        _require(
            _docker(
                "run", "--rm", "-d", "--name", args.container,
                "--label", f"scipal.test.project={docker_project_name()}",
                "-e", "POSTGRES_PASSWORD=e2e",
                "-e", "POSTGRES_DB=scipal_test_core",
                "-p", f"{args.port}:5432",
                args.image,
            ),
            "docker run",
        )
        created = True
        _wait_for_postgres(args.container)
        with psycopg.connect(_dsn(args.port, "postgres"), autocommit=True) as pg:
            for role in ROLES:
                pg.execute(
                    f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles "
                    f"WHERE rolname='{role}') THEN CREATE ROLE {role} "
                    f"LOGIN PASSWORD 'e2e'; END IF; END $$;"
                )
            pg.execute("CREATE DATABASE scipal_bench")
        _apply_base(args.container)
        _apply_migrations(args.port)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            tmp_path = Path(tmp)
            if not BM25_FIXTURE.is_file():
                raise RuntimeError(f"BM25 fixture missing: {BM25_FIXTURE}")
            _seed_corpus(args.port)
            _clone_corpus(args.port)
            env_path = tmp_path / "env-pg.env"
            _write_env(args.port, BM25_FIXTURE, env_path)
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/run_env_tests.py",
                    "--suite", "env-pg",
                    "--env-file", str(env_path),
                    "--workers", "1",
                ],
                cwd=ROOT,
            )
            return proc.returncode
    finally:
        if created and not args.keep:
            _docker("rm", "-f", args.container)
        elif created:
            print(f"kept container {args.container} on port {args.port}")


if __name__ == "__main__":
    raise SystemExit(main())
