#!/usr/bin/env python3
"""Garbage-collect ephemeral artifact payloads.

Dry-run by default. Use --apply to delete the payload bytes and mark the
manifest pointer empty. Formal/private/classified artifacts are never touched.
"""
from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg


def _dsn(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is required")
    return value.replace("@host.docker.internal:", "@127.0.0.1:")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.days < 1:
        raise SystemExit("days must be >= 1")

    core_dsn = _dsn("SCIPAL_CORE_DSN")
    artifacts_dsn = _dsn("SCIPAL_ARTIFACTS_DSN")
    with psycopg.connect(core_dsn) as core:
        rows = core.execute(
            "SELECT artifact_id,created_at FROM publication.artifact_manifest "
            "WHERE storage_mode='ephemeral' AND state='draft' "
            "AND created_at < now() - (%s * interval '1 day') "
            "ORDER BY created_at",
            (args.days,),
        ).fetchall()
        if not rows:
            print("gc: no expired ephemeral artifacts")
            return 0

        with psycopg.connect(artifacts_dsn) as artifacts:
            for artifact_id, created_at in rows:
                if args.apply:
                    payload_row = artifacts.execute(
                        "DELETE FROM artifact_payloads WHERE artifact_id=%s "
                        "RETURNING storage_kind, object_key",
                        (artifact_id,),
                    ).fetchone()
                    artifacts.commit()
                else:
                    payload_row = artifacts.execute(
                        "SELECT storage_kind, object_key FROM artifact_payloads "
                        "WHERE artifact_id=%s",
                        (artifact_id,),
                    ).fetchone()
                deleted = 1 if payload_row else 0
                if args.apply and payload_row:
                    storage_kind, object_key = str(payload_row[0] or "postgres"), str(payload_row[1] or "")
                    if storage_kind not in {"postgres", "database", "bytea"} and object_key:
                        object_store_for_kind(storage_kind).delete(object_key)
                if args.apply:
                    core.execute(
                        "UPDATE publication.artifact_manifest SET storage_ref='',updated_at=now() "
                        "WHERE artifact_id=%s",
                        (artifact_id,),
                    )
                    core.execute(
                        "INSERT INTO publication.artifact_manifest_events (event_id,artifact_id,action,actor,note) "
                        "VALUES (%s,%s,'gc:ephemeral','system',%s)",
                        ("aevt_" + uuid.uuid4().hex[:16], artifact_id,
                         f"deleted payload; created_at={created_at}"),
                    )
                    core.commit()
                print(
                    f"{'APPLY' if args.apply else 'DRY'} {artifact_id} "
                    f"created_at={created_at} payload_deleted={deleted}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
