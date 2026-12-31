"""N0 orchestrator: route items and invoke lane adapters."""

from __future__ import annotations

from typing import Any, Protocol

from services.imports import session
from services.imports.html_quality import QualityRejected
from services.imports.router import route
from services.observability.tracing import span


class SlotAdapter(Protocol):
    def process(self, item: dict[str, Any]) -> str: ...


def process_import(
    import_id: str,
    *,
    paper_adapter: SlotAdapter | None = None,
    code_adapter: SlotAdapter | None = None,
) -> dict[str, Any]:
    payload = session.get_import(import_id)
    tenant_id = str(payload.get("tenant_id") or "")
    processed = 0
    failed = 0
    review = 0
    for item in payload["items"]:
        status = item["status"]
        if status in {"draft", "indexed", "failed", "quarantined", "needs_review"}:
            continue
        if tenant_id:
            # Re-check the boundary at processing time so a tampered DB row or
            # a path swapped after creation cannot be read.
            try:
                session.validate_item_paths(tenant_id, item)
            except session.ImportSessionError as exc:
                failed += 1
                session.set_item_status(
                    import_id, item["item_id"], "failed", str(exc)[:500],
                )
                continue
        routed = route(item["source_kind"])
        if routed.lane == "quarantine":
            session.set_item_status(import_id, item["item_id"], "quarantined", routed.reason)
            continue
        session.set_item_status(import_id, item["item_id"], "routed")
        adapter = paper_adapter if routed.lane == "paper" else code_adapter
        if adapter is None:
            session.set_item_status(
                import_id,
                item["item_id"],
                "routed",
                f"adapter not configured for {routed.lane} lane",
            )
            continue
        try:
            with span("import.paper" if routed.lane == "paper" else "import.code", "service", {"item_id": item["item_id"]}):
                result = adapter.process(item)
            session.set_item_status(import_id, item["item_id"], result)
            processed += 1
        except QualityRejected as exc:
            review += 1
            session.set_item_status(import_id, item["item_id"], "needs_review", str(exc)[:500])
        except Exception as exc:  # noqa: BLE001
            failed += 1
            session.set_item_status(import_id, item["item_id"], "failed", str(exc)[:500])
    if failed:
        final = "partial"
    elif review:
        final = "review"
    elif processed:
        final = "completed"
    else:
        final = "queued"
    session.finalize_session(import_id, processed=processed, failed=failed, status=final)
    result = session.get_import(import_id)
    from services.imports import tracking

    tracking.sync_finished(result)
    return result
