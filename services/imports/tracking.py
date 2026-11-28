"""Best-effort bridge from ImportSession to P7 ingest tracking.

The import pipeline must never fail because tracking is disabled or its schema
is missing. All writes are therefore guarded and swallowed here.
"""
from __future__ import annotations

from typing import Any


def _store():
    from plugins.ingest_tracking import store

    return store


def enabled() -> bool:
    try:
        store = _store()
        return bool(store.enabled() and store.schema_ready())
    except Exception:
        return False


def _quality(item: dict[str, Any]) -> str:
    status = str(item.get("status") or "")
    if status in {"built", "indexed"}:
        return "clean"
    if status in {"needs_review", "quarantined"}:
        return "needs_review"
    if status == "failed":
        return "rejected"
    return "warning"


def _flags(item: dict[str, Any]) -> list[dict[str, Any]]:
    error = str(item.get("error") or "").strip()
    if not error:
        return []
    return [
        {
            "code": str(item.get("error_code") or "IMPORT_ERROR"),
            "severity": "error" if item.get("status") == "failed" else "warn",
            "message": error[:500],
        }
    ]


def sync_created(payload: dict[str, Any]) -> bool:
    if not enabled():
        return False
    try:
        _store().create_batch(
            str(payload["import_id"]),
            str(payload.get("origin") or "import"),
            int(payload.get("total_items") or len(payload.get("items") or [])),
            {"import_id": payload["import_id"], "source": "ImportSession"},
        )
        return True
    except Exception:
        return False


def sync_finished(payload: dict[str, Any]) -> bool:
    if not enabled():
        return False
    try:
        store = _store()
        batch_id = str(payload["import_id"])
        existing = store.get_batch(batch_id)
        if existing and existing.get("status") == "finished":
            return True
        if not existing:
            store.create_batch(
                batch_id,
                str(payload.get("origin") or "import"),
                int(payload.get("total_items") or len(payload.get("items") or [])),
                {"import_id": batch_id, "source": "ImportSession"},
            )
        counts = {"clean": 0, "warning": 0, "needs_review": 0, "duplicate": 0, "rejected": 0}
        for item in payload.get("items") or []:
            quality = _quality(item)
            counts[quality] += 1
            item_id = store.add_item(
                batch_id,
                str(item.get("source_uri") or item.get("item_id") or ""),
                (item.get("parsed_json") or {}).get("paper_id"),
                quality,
                _flags(item),
            )
            for flag in _flags(item):
                store.add_finding(
                    batch_id,
                    item_id,
                    flag["code"],
                    flag["severity"],
                    flag["message"],
                    flag,
                )
        store.finish_batch(batch_id, counts)
        return True
    except Exception:
        return False
