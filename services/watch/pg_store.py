"""PostgreSQL WatchStore (G3.10f4 P1)."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Optional

from services.db.pg_pool import pg_connection
from services.watch.errors import WatchStoreError
from services.watch import pg_read, pg_writes
from services.watch.profile_config import (
    INTERVAL_DAYS_DEFAULT,
    INTERVAL_DAYS_MAX,
    INTERVAL_DAYS_MIN,
    PROFILE_CHOICES,
    PROFILE_INT_BOUNDS,
    normalize_profile_int,
)
from services.watch.repo import now_iso
from services.db.tenant_pilot import set_search_path


def _pg():
    try:
        pg = pg_connection()
    except Exception as exc:
        raise WatchStoreError(
            "watch requires PostgreSQL; set SCIPAL_CORE_DSN/SCIPAL_PG_DSN "
            "and apply the deploy/sql migrations"
        ) from exc
    set_search_path(pg, "watch")
    return pg


FEEDBACK_VALUES = {"useful", "not_useful"}


def validate_interval_days(value: Any) -> int:
    """Return a valid integer interval in days, or raise ValueError."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("interval_days must be an integer between 1 and 365")
    if value < INTERVAL_DAYS_MIN or value > INTERVAL_DAYS_MAX:
        raise ValueError("interval_days must be an integer between 1 and 365")
    return value


def _validate_bounded_int(name: str, value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    if value < minimum or value > maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    return value


def validate_profile_config(data: Dict[str, Any]) -> Dict[str, Any]:
    """Reject unsupported/invalid watch settings before they reach storage."""
    out = dict(data)
    for field, (minimum, maximum) in PROFILE_INT_BOUNDS.items():
        if field in out:
            if out[field] is None:
                raise ValueError(f"{field} is required")
            out[field] = _validate_bounded_int(field, out[field], minimum, maximum)
    for field, allowed in PROFILE_CHOICES.items():
        if field not in out:
            continue
        value = out[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be one of {sorted(allowed)}")
        normalized = value.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"{field} must be one of {sorted(allowed)}")
        out[field] = normalized
    if "enabled" in out:
        value = out["enabled"]
        if isinstance(value, bool):
            out["enabled"] = int(value)
        elif value in (0, 1) and not isinstance(value, bool):
            out["enabled"] = int(value)
        else:
            raise ValueError("enabled must be 0 or 1")
    if "metric_min" in out and out["metric_min"] is not None:
        value = out["metric_min"]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("metric_min must be a number")
        number = float(value)
        if not math.isfinite(number) or number < 0 or number > 1000:
            raise ValueError("metric_min must be between 0 and 1000")
        out["metric_min"] = number
    return out


def validate_feedback(value: Any) -> str:
    if not isinstance(value, str) or value not in FEEDBACK_VALUES:
        raise ValueError("feedback must be useful or not_useful")
    return value


def profile_int(
    profile: Dict[str, Any],
    field: str,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    """Safe read-side fallback for legacy/invalid preference values."""
    return normalize_profile_int(profile.get(field), default, minimum, maximum)


def enabled() -> bool:
    return True


def connect(db_path=None):
    return None


def list_profiles(
    conn,
    owner: Optional[str] = None,
    workspace_id: Optional[str] = None,
) -> List[Dict]:
    return pg_read.list_profiles(owner, workspace_id)


def get_profile(
    conn,
    profile_id: int,
    owner: Optional[str] = None,
    workspace_id: Optional[str] = None,
) -> Optional[Dict]:
    return pg_read.get_profile(profile_id, owner, workspace_id)


def create_profile(conn, data: Dict[str, Any]) -> int:
    data = dict(data)
    raw_interval = data.get("interval_days")
    data["interval_days"] = (
        INTERVAL_DAYS_DEFAULT
        if raw_interval is None
        else validate_interval_days(raw_interval)
    )
    defaults = {
        "window_days": 7,
        "top_journal_count": 30,
        "max_items": 3,
        "same_journal_limit": 2,
        "language": "zh",
        "delivery": "dsh",
        "metric_type": "openalex",
        "enabled": 1,
    }
    for field, default in defaults.items():
        if field not in data or data[field] is None:
            data[field] = default
    data = validate_profile_config(data)
    fields = [
        "owner", "workspace_id", "name", "field_text", "keywords", "openalex_topic_ids", "interval_days",
        "window_days", "top_journal_count", "max_items", "same_journal_limit",
        "metric_type", "metric_min", "language", "delivery", "enabled",
    ]
    values = [data.get(f) for f in fields]
    if values[-1] is None:
        values[-1] = 1
    if isinstance(data.get("openalex_topic_ids"), (list, tuple)):
        values[5] = json.dumps(list(data["openalex_topic_ids"]))
    if not data.get("name"):
        raise ValueError("name required")
    payload = {field: values[index] for index, field in enumerate(fields)}
    payload["owner"] = data.get("owner") or "default"
    payload["workspace_id"] = data.get("workspace_id") or "ws_default"
    payload["created_at"] = now_iso()
    return pg_writes.create_profile(payload)


def update_profile(conn, profile_id: int, data: Dict[str, Any]) -> None:
    allowed = {
        "name", "field_text", "keywords", "openalex_topic_ids", "interval_days",
        "window_days", "top_journal_count", "max_items", "same_journal_limit",
        "metric_type", "metric_min", "language", "delivery", "enabled",
        "last_run_at", "next_run_at", "last_push_at", "last_heartbeat_at",
    }
    updates = {k: v for k, v in data.items() if k in allowed}
    if "interval_days" in updates:
        updates["interval_days"] = validate_interval_days(updates["interval_days"])
    updates = validate_profile_config(updates)
    if "openalex_topic_ids" in updates and isinstance(updates["openalex_topic_ids"], (list, tuple)):
        updates["openalex_topic_ids"] = json.dumps(list(updates["openalex_topic_ids"]))
    if updates:
        pg_writes.update_profile(profile_id, updates)


def delete_profile(conn, profile_id: int) -> None:
    pg_writes.delete_profile(profile_id)


def list_journals(conn, profile_id: int) -> List[Dict]:
    pg = _pg()
    try:
        rows = pg.execute(
            "SELECT * FROM watch_profile_journals WHERE profile_id = %s ORDER BY issn_l",
            (profile_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        pg.close()


def set_journals(
    conn,
    profile_id: int,
    entries: List[Dict],
    workspace_id: str = "ws_default",
) -> None:
    pg_writes.replace_journals(
        profile_id, entries, now_iso(), workspace_id=workspace_id
    )


def upsert_journal(conn, journal: Dict) -> None:
    pg = _pg()
    try:
        pg.execute(
            "INSERT INTO journal_catalog "
            "(issn_l, name, openalex_source_id, sjr, sjr_quartile, metric_year, works_count, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (issn_l) DO UPDATE SET name=EXCLUDED.name, "
            "openalex_source_id=EXCLUDED.openalex_source_id, sjr=EXCLUDED.sjr, "
            "sjr_quartile=EXCLUDED.sjr_quartile, metric_year=EXCLUDED.metric_year, "
            "works_count=EXCLUDED.works_count, updated_at=EXCLUDED.updated_at",
            (
                journal.get("issn_l"), journal.get("name"),
                journal.get("openalex_source_id"), journal.get("sjr"),
                journal.get("sjr_quartile"), journal.get("metric_year"),
                journal.get("works_count"), now_iso(),
            ),
        )
        pg.commit()
    finally:
        pg.close()


def journal_metrics(conn, issns: List[str]) -> Dict[str, Dict]:
    if not issns:
        return {}
    marks = ",".join("%s" for _ in issns)
    pg = _pg()
    try:
        rows = pg.execute(
            f"SELECT * FROM journal_catalog WHERE issn_l IN ({marks})", issns
        ).fetchall()
        return {row["issn_l"]: dict(row) for row in rows}
    finally:
        pg.close()


def dedup_key(doi: Optional[str], title: Optional[str]) -> str:
    if doi:
        return f"doi:{doi.strip().lower().replace('https://doi.org/', '')}"
    normalized = "".join(ch for ch in (title or "").lower() if ch.isalnum())
    return f"title:{hashlib.sha1(normalized.encode()).hexdigest()}"


def seen(conn, profile_id: int, key: str) -> bool:
    pg = _pg()
    try:
        return pg.execute(
            "SELECT 1 FROM watch_seen WHERE profile_id = %s AND dedup_key = %s",
            (profile_id, key),
        ).fetchone() is not None
    finally:
        pg.close()


def mark_seen(
    conn,
    profile_id: int,
    key: str,
    paper_id: Optional[str],
    workspace_id: str = "ws_default",
) -> None:
    pg_writes.mark_seen(
        {
            "profile_id": profile_id,
            "dedup_key": key,
            "paper_id": paper_id,
            "workspace_id": workspace_id,
            "first_seen_at": now_iso(),
        }
    )


def paper_exists(
    conn,
    doi: Optional[str],
    workspace_id: Optional[str] = None,
) -> Optional[str]:
    if not doi:
        return None
    pg = _pg()
    try:
        if workspace_id:
            row = pg.execute(
                "SELECT paper_id FROM papers "
                "WHERE lower(doi) = lower(%s) AND workspace_id = %s LIMIT 1",
                (doi, workspace_id),
            ).fetchone()
        else:
            row = pg.execute(
                "SELECT paper_id FROM papers WHERE lower(doi) = lower(%s) LIMIT 1",
                (doi,),
            ).fetchone()
        return row["paper_id"] if row else None
    finally:
        pg.close()


def create_run(
    conn,
    profile_id: int,
    start: str,
    end: str,
    owner: str = "default",
    workspace_id: str = "ws_default",
) -> int:
    return pg_writes.create_run(
        {
            "owner": owner,
            "workspace_id": workspace_id,
            "profile_id": profile_id,
            "window_start": start,
            "window_end": end,
            "started_at": now_iso(),
        }
    )


def finish_run(conn, run_id: int, **stats) -> None:
    fields = [
        "status", "found", "selected", "imported_full", "imported_abstract",
        "skipped", "digest_md", "heartbeat", "error",
    ]
    updates = {k: stats[k] for k in fields if k in stats}
    updates["finished_at"] = now_iso()
    pg_writes.update_run(run_id, updates)


def get_run(conn, run_id: int) -> Optional[Dict]:
    return pg_read.get_run(run_id)


def list_runs(conn, profile_id: int, limit: int = 20) -> List[Dict]:
    return pg_read.list_runs(profile_id, limit)


def add_item(conn, run_id: int, profile_id: int, item: Dict) -> int:
    return pg_writes.create_item(
        {
            "owner": item.get("owner") or "default",
            "workspace_id": item.get("workspace_id") or "ws_default",
            "run_id": run_id,
            "profile_id": profile_id,
            "paper_id": item.get("paper_id"),
            "doi": item.get("doi"),
            "title": item.get("title"),
            "journal": item.get("journal"),
            "abstract": item.get("abstract"),
            "published": item.get("published"),
            "score": item.get("score"),
            "reason": item.get("reason"),
            "acquisition": item.get("acquisition"),
        }
    )


def list_items(conn, run_id: int) -> List[Dict]:
    pg = _pg()
    try:
        rows = pg.execute(
            "SELECT * FROM watch_items WHERE run_id = %s ORDER BY score DESC", (run_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        pg.close()


def mark_item_read(conn, item_id: int) -> None:
    pg_writes.update_item(item_id, {"status": "read", "read_at": now_iso()})


def set_item_feedback(conn, item_id: int, feedback: str) -> None:
    feedback = validate_feedback(feedback)
    pg_writes.update_item(
        item_id, {"feedback": feedback, "feedback_at": now_iso()}
    )

def delete_journal(conn, profile_id: int, issn_l: str) -> None:
    pg_writes.delete_journal(profile_id, issn_l)

def get_item(conn, item_id: int):
    pg = _pg()
    try:
        row = pg.execute("SELECT * FROM watch_items WHERE id = %s", (item_id,)).fetchone()
        return dict(row) if row else None
    finally:
        pg.close()
