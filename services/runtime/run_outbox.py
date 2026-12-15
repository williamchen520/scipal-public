"""Durable run-event outbox reader (B3)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from services.db.pg_pool import core_connection


@dataclass(frozen=True)
class OutboxEvent:
    id: int
    run_id: str
    kind: str
    payload: dict[str, Any]
    idempotency_key: str
    created_at: Any = None


def pending_events(limit: int = 100) -> list[OutboxEvent]:
    with core_connection() as pg:
        rows = pg.execute(
            "SELECT id,run_id,kind,payload_json,idempotency_key,created_at "
            "FROM experiment_run_events WHERE published_at IS NULL "
            "ORDER BY id LIMIT %s",
            (max(1, min(int(limit), 1000)),),
        ).fetchall()
    result = []
    for row in rows:
        payload = row["payload_json"] or {}
        if isinstance(payload, str):
            payload = json.loads(payload)
        result.append(OutboxEvent(
            id=int(row["id"]), run_id=str(row["run_id"]), kind=str(row["kind"]),
            payload=payload if isinstance(payload, dict) else {},
            idempotency_key=str(row["idempotency_key"]), created_at=row.get("created_at"),
        ))
    return result


def mark_published(event_ids: list[int]) -> int:
    if not event_ids:
        return 0
    with core_connection() as pg:
        rowcount = pg.execute(
            "UPDATE experiment_run_events SET published_at=now() "
            "WHERE id = ANY(%s) AND published_at IS NULL",
            (event_ids,),
        ).rowcount
        pg.commit()
    return int(rowcount or 0)


def publish_pending(dispatch: Callable[[OutboxEvent], Any], limit: int = 100) -> int:
    events = pending_events(limit)
    published: list[int] = []
    for event in events:
        dispatch(event)
        published.append(event.id)
    return mark_published(published)
