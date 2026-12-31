#!/usr/bin/env python3
"""Restore watch_profile config rows from the NS-07 backup table.

Dry-run is the default; pass ``--apply`` to write the snapshot back.
The backup tables are created by
``deploy/sql/154_watch_profile_config_normalization.sql``.
"""

from __future__ import annotations

import argparse
import os

SCHEMAS = ("public", "lib_ws_default")
COLUMNS = (
    "name",
    "field_text",
    "keywords",
    "openalex_topic_ids",
    "interval_days",
    "window_days",
    "top_journal_count",
    "max_items",
    "same_journal_limit",
    "metric_type",
    "metric_min",
    "language",
    "delivery",
    "enabled",
    "last_run_at",
    "next_run_at",
    "last_push_at",
    "last_heartbeat_at",
    "created_at",
    "owner",
    "workspace_id",
)


def restore_statement(schema: str) -> str:
    """Build the single-row restore statement for an allowlisted schema."""
    if schema not in SCHEMAS:
        raise ValueError(f"unsupported schema: {schema}")
    columns = ", ".join(COLUMNS)
    snapshot_columns = ", ".join(f"s.{column}" for column in COLUMNS)
    return (
        f"UPDATE {schema}.watch_profiles AS wp "
        f"SET ({columns}) = ("
        f"SELECT {snapshot_columns} "
        f"FROM jsonb_populate_record(NULL::{schema}.watch_profiles, b.snapshot) AS s"
        f") "
        f"FROM {schema}.watch_profile_config_backup AS b "
        "WHERE wp.id = b.profile_id AND b.profile_id = %s"
    )


def _dsn(value: str) -> str:
    return (
        value
        or os.environ.get("SCIPAL_CORE_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_DSN", "").strip()
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", choices=SCHEMAS, default="public")
    parser.add_argument("--dsn", default="")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    dsn = _dsn(args.dsn)
    if not dsn:
        print("missing DSN: pass --dsn or set SCIPAL_CORE_DSN/SCIPAL_PG_DSN")
        return 2
    import psycopg

    statement = restore_statement(args.schema)
    with psycopg.connect(dsn) as pg:
        rows = pg.execute(
            f"SELECT profile_id FROM {args.schema}.watch_profile_config_backup "
            "ORDER BY profile_id"
        ).fetchall()
        ids = [row[0] for row in rows]
        print(
            f"schema={args.schema} backup_rows={len(ids)} apply={args.apply}"
        )
        if not args.apply:
            print("dry-run: pass --apply to restore")
            return 0
        for profile_id in ids:
            pg.execute(statement, (profile_id,))
        pg.commit()
    print(f"restored={len(ids)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
