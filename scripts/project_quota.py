#!/usr/bin/env python3
"""Manage persistent project quota configuration."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Iterable

from services.scheduler.project_quota import (
    PostgresProjectQuotaStore,
    ProjectQuota,
    ProjectQuotaError,
)


def parse_task_type_limits(values: Iterable[str] | None) -> dict[str, int]:
    limits: dict[str, int] = {}
    for raw in values or ():
        text = str(raw or "").strip()
        if "=" not in text:
            raise ProjectQuotaError("task type limit must be TYPE=LIMIT")
        name, value = text.split("=", 1)
        name = name.strip()
        if not name:
            raise ProjectQuotaError("task type name is required")
        try:
            limit = int(value.strip())
        except ValueError as exc:
            raise ProjectQuotaError("task type limit must be an integer") from exc
        if limit < 0:
            raise ProjectQuotaError("task type limit must be non-negative")
        limits[name] = limit
    return limits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    set_parser = sub.add_parser("set", help="create or update a project quota")
    set_parser.add_argument("--project", required=True)
    set_parser.add_argument("--max-queued", type=int)
    set_parser.add_argument("--max-running", type=int)
    set_parser.add_argument("--priority", type=int)
    set_parser.add_argument(
        "--task-type-limit", action="append",
        metavar="TYPE=LIMIT",
    )
    set_parser.add_argument(
        "--clear-task-type-limits", action="store_true",
        help="replace task-type limits with an empty map",
    )
    set_parser.add_argument("--actor", default="cli")

    show_parser = sub.add_parser("show", help="show a project quota")
    show_parser.add_argument("--project", required=True)
    sub.add_parser("list", help="list all project quotas")
    delete_parser = sub.add_parser("delete", help="delete a project quota")
    delete_parser.add_argument("--project", required=True)
    delete_parser.add_argument("--actor", default="cli")

    args = parser.parse_args(argv)
    store = PostgresProjectQuotaStore()
    try:
        if args.command == "set":
            if args.clear_task_type_limits and args.task_type_limit:
                raise ProjectQuotaError(
                    "--clear-task-type-limits cannot be combined with --task-type-limit",
                )
            existing = store.get_quota(args.project) or ProjectQuota(args.project)
            if args.clear_task_type_limits:
                limits: dict[str, int] = {}
            elif args.task_type_limit is not None:
                limits = parse_task_type_limits(args.task_type_limit)
            else:
                limits = dict(existing.task_type_limits)
            quota = ProjectQuota(
                project_id=args.project,
                max_queued=(
                    existing.max_queued if args.max_queued is None else args.max_queued
                ),
                max_running=(
                    existing.max_running if args.max_running is None else args.max_running
                ),
                priority=existing.priority if args.priority is None else args.priority,
                task_type_limits=limits,
            )
            value = store.set_quota(quota, actor=args.actor)
            print(json.dumps(value.as_dict(), ensure_ascii=False, sort_keys=True))
            return 0
        if args.command == "list":
            values = store.list_quotas()
            print(json.dumps(
                [value.as_dict() for value in values],
                ensure_ascii=False, sort_keys=True,
            ))
            return 0
        if args.command == "delete":
            deleted = store.delete_quota(args.project, actor=args.actor)
            print(json.dumps({"deleted": deleted, "project_id": args.project}))
            return 0 if deleted else 1
        value = store.get_quota(args.project)
        if value is None:
            print(f"project quota not found: {args.project}", file=sys.stderr)
            return 1
        print(json.dumps(value.as_dict(), ensure_ascii=False, sort_keys=True))
        return 0
    except ProjectQuotaError as exc:
        print(f"project quota error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
