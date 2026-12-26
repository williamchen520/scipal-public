#!/usr/bin/env python3
"""T4 test database policy and per-run clone provisioning."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlparse, urlunparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.test_env import PRODUCTION_DATABASES, REQUIRED_KEYS, database_name, validate_env


class TestDatabaseError(RuntimeError):
    pass


ADMIN_DSN_KEYS = ("SCIPAL_TEST_ADMIN_DSN", "SCIPAL_PG_ADMIN_DSN")
DSN_SKIP_KEYS = set(ADMIN_DSN_KEYS)


def _is_test_name(name: str) -> bool:
    return "test" in str(name or "").lower()


def validate_isolated_env(env: Mapping[str, str]) -> list[str]:
    """Stricter than validate_env: env-suite databases must be test databases."""
    errors = validate_env(env)
    for key, value in env.items():
        if not str(key).endswith("_DSN"):
            continue
        name = database_name(str(value or ""))
        if name in PRODUCTION_DATABASES:
            errors.append(f"{key}: production database {name!r} is forbidden")
    for key in REQUIRED_KEYS:
        name = database_name(str(env.get(key, "") or ""))
        if name and not _is_test_name(name):
            errors.append(f"{key}: isolated env requires a *test* database, got {name!r}")
    return errors


def _admin_dsn(env: Mapping[str, str]) -> str:
    base_names = {
        database_name(str(env.get(key, "") or ""))
        for key in REQUIRED_KEYS
        if database_name(str(env.get(key, "") or ""))
    }
    for key in ADMIN_DSN_KEYS:
        value = str(env.get(key, "") or "").strip()
        if value:
            name = database_name(value)
            if name in PRODUCTION_DATABASES:
                raise TestDatabaseError(f"{key}: production database is forbidden")
            if name in base_names:
                raise TestDatabaseError(
                    f"{key}: admin DSN must use a maintenance database, not a base test database: {name!r}"
                )
            return value
    for key in ("SCIPAL_PG_OWNER_DSN", "SCIPAL_PG_DSN"):
        value = str(env.get(key, "") or "").strip()
        if value:
            name = database_name(value)
            if name in PRODUCTION_DATABASES:
                raise TestDatabaseError(f"{key}: production database is forbidden")
            if name in base_names:
                raise TestDatabaseError(
                    f"{key}: admin DSN must use a maintenance database, not a base test database: {name!r}"
                )
            return value
    raise TestDatabaseError(
        "no admin DSN: set SCIPAL_TEST_ADMIN_DSN or SCIPAL_PG_ADMIN_DSN"
    )


def _safe_token(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "", value).lower()[:16] or "run"


def isolated_database_name(base: str, run_id: str, shard_index: int) -> str:
    base_name = database_name(base) or str(base or "").strip()
    if not base_name or not _is_test_name(base_name):
        raise TestDatabaseError(f"base database must contain test: {base_name!r}")
    suffix = f"_{_safe_token(run_id)}_{int(shard_index)}"
    keep = max(1, 63 - len(suffix))
    target = f"{base_name[:keep]}{suffix}"
    if not _is_test_name(target):
        raise TestDatabaseError(f"isolated database must contain test: {target!r}")
    return target


def rewrite_database_name(dsn: str, database: str) -> str:
    parsed = urlparse(str(dsn or "").strip())
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise TestDatabaseError(f"not a PostgreSQL DSN: {dsn!r}")
    return urlunparse(parsed._replace(path=f"/{database}"))


def rewrite_env(env: Mapping[str, str], run_id: str, shard_index: int) -> tuple[dict[str, str], dict[str, str]]:
    """Rewrite test DSNs to per-run/per-shard clones; return env and base->target map."""
    result = dict(env)
    targets: dict[str, str] = {}
    for key, value in env.items():
        if key in DSN_SKIP_KEYS or not str(key).endswith("_DSN"):
            continue
        name = database_name(str(value or ""))
        if not name or name in PRODUCTION_DATABASES or not _is_test_name(name):
            continue
        target = targets.setdefault(name, isolated_database_name(name, run_id, shard_index))
        result[key] = rewrite_database_name(str(value), target)
    return result, targets


class TestDatabaseProvisioner:
    """Clone isolated test databases for one worker and clean them up."""

    def __init__(self, env: Mapping[str, str]) -> None:
        self.base_env = dict(env)
        self.admin_dsn = _admin_dsn(env)
        self.created: list[str] = []
        self._conn = None

    def _connect(self):
        if self._conn is None:
            try:
                import psycopg
            except ImportError as exc:  # pragma: no cover - dependency is installed
                raise TestDatabaseError("psycopg is required for test database isolation") from exc
            self._conn = psycopg.connect(self.admin_dsn, autocommit=True)
        return self._conn

    def prepare(self, run_id: str, shard_index: int) -> dict[str, str]:
        rewritten, targets = rewrite_env(self.base_env, run_id, shard_index)
        if not targets:
            raise TestDatabaseError("no test DSNs found for database isolation")
        from psycopg import sql

        conn = self._connect()
        try:
            for base, target in targets.items():
                if target in self.created:
                    continue
                conn.execute(
                    sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                        sql.Identifier(target),
                        sql.Identifier(base),
                    )
                )
                self.created.append(target)
        except Exception as exc:  # noqa: BLE001
            self.cleanup()
            if isinstance(exc, TestDatabaseError):
                raise
            raise TestDatabaseError(f"could not create isolated test database: {exc}") from exc
        return rewritten

    def cleanup(self) -> None:
        if self._conn is None:
            return
        from psycopg import sql

        errors = []
        for target in reversed(list(self.created)):
            try:
                self._conn.execute(
                    sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(target))  # sql_guard: allow
                )
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{target}: {exc}")
        self.created.clear()
        self._conn.close()
        self._conn = None
        if errors:
            raise TestDatabaseError("could not clean isolated test database: " + "; ".join(errors))

    def __enter__(self) -> "TestDatabaseProvisioner":
        return self

    def __exit__(self, *_exc) -> None:
        self.cleanup()
