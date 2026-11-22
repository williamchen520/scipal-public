"""S5 read-only dataset/corpus version catalog."""
from __future__ import annotations

from collections import Counter
from typing import Any

from services.db.pg_pool import core_connection


def normalize_versions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows:
        key = (
            str(row.get("snapshot") or ""),
            str(row.get("model_version") or ""),
            str(row.get("env_hash") or ""),
        )
        item = grouped.setdefault(
            key,
            {
                "snapshot": key[0],
                "model_version": key[1],
                "env_hash": key[2],
                "runs": 0,
                "first_seen": row.get("started_at"),
                "last_seen": row.get("started_at"),
            },
        )
        item["runs"] += 1
        started = str(row.get("started_at") or "")
        if started and (not item["first_seen"] or started < str(item["first_seen"])):
            item["first_seen"] = started
        if started and (not item["last_seen"] or started > str(item["last_seen"])):
            item["last_seen"] = started
    return sorted(grouped.values(), key=lambda x: (x["snapshot"], x["model_version"], x["env_hash"]))


def catalog() -> dict[str, Any]:
    with core_connection() as pg:
        runs = [
            dict(row)
            for row in pg.execute(
                "SELECT snapshot,model_version,env_hash,started_at FROM rag_runs "
                "WHERE coalesce(snapshot,'') <> '' ORDER BY started_at"
            ).fetchall()
        ]
        batches = [
            dict(row)
            for row in pg.execute(
                "SELECT batch_id,source,total,status,clean,warning,needs_review,duplicate,rejected,"
                "created_at,finished_at FROM ingest_tracking_batches ORDER BY created_at"
            ).fetchall()
        ]
        experiments = [
            dict(row)
            for row in pg.execute(
                "SELECT experiment_id,revision,hash,created_at FROM experiment_revisions "
                "ORDER BY created_at"
            ).fetchall()
        ]
    return {
        "corpus_versions": normalize_versions(runs),
        "ingest_batches": batches,
        "experiment_revisions": experiments,
        "counts": {
            "corpus_versions": len({(r["snapshot"], r["model_version"], r["env_hash"]) for r in runs}),
            "ingest_batches": len(batches),
            "experiment_revisions": len(experiments),
        },
        "limits": [
            "Read-only catalog; evidence does not yet enforce corpus_snapshot_id.",
            "No new version table was created.",
        ],
    }
