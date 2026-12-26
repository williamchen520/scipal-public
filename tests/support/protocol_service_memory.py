"""In-memory ProtocolService for tests."""

from __future__ import annotations

import html as html_lib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from services.protocols.render import render_protocol_markdown


RUN_STATUSES = ("planned", "running", "completed", "failed")
_STORES: dict[str, dict] = {}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _run_status(value: Any) -> str:
    status = _text(value).lower() or "planned"
    return status if status in RUN_STATUSES else "planned"


def _done_steps(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return []
        return [str(item) for item in parsed] if isinstance(parsed, list) else []
    return []


def _run_row(row: dict) -> dict[str, Any]:
    record = dict(row)
    record["done_steps"] = _done_steps(record.get("done_steps"))
    return record


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _first(mapping: Mapping, *keys: str) -> str:
    for key in keys:
        value = mapping.get(key)
        if value not in (None, "", [], {}):
            return _text(value)
    return ""


def _normalize_protocol_id(value: Any) -> str:
    text = str(value or "").strip()
    for pattern in (r"(\d+)\s*$", r"protocols_io_(\d+)", r"(\d{2,})"):
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return text


def _html_text(value: Any) -> str:
    text = html_lib.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _duration(value: Any) -> str:
    text = _text(value)
    return "" if text in {"0", "0:00", "0.0"} else text


def _reagents(step: Mapping) -> list[str]:
    for key in ("reagents", "components", "materials", "reagents_list"):
        value = step.get(key)
        if isinstance(value, list):
            result = []
            for item in value:
                if isinstance(item, Mapping):
                    result.append(_first(item, "name", "title", "reagent"))
                else:
                    result.append(_text(item))
            return [item for item in result if item]
    return []


def _state(db_path) -> dict:
    return _STORES.setdefault(
        str(Path(db_path)),
        {"protocols": {}, "steps": {}, "runs": {}, "files": {}},
    )


class ProtocolService:
    MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
    MAX_RUN_ATTACHMENT_BYTES = 100 * 1024 * 1024

    def __init__(
        self,
        db_path: str | Path,
        client: Any | None = None,
        storage_root: str | Path | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.client = client
        self.storage_root = (
            Path(storage_root) if storage_root else self.db_path.parent / "experiments"
        )

    def ensure_schema(self) -> None:
        _state(self.db_path)

    def import_payload(self, payload: Mapping[str, Any], *, url: str = "") -> dict[str, Any]:
        protocol = payload.get("protocol") if isinstance(payload.get("protocol"), Mapping) else payload
        protocol_id = _first(protocol, "id", "protocol_id", "guid") or _first(
            payload, "protocol_id"
        )
        if not protocol_id:
            raise ValueError("payload has no protocol id")
        title = _first(protocol, "title", "name")
        doi_value = protocol.get("doi") or {}
        doi = (
            _first(doi_value, "doi")
            if isinstance(doi_value, Mapping)
            else _text(doi_value)
        )
        steps = protocol.get("steps") or payload.get("steps") or []
        if isinstance(steps, Mapping):
            steps = steps.get("steps") or []
        parsed_steps = []
        for ordinal, step in enumerate(steps, 1):
            if not isinstance(step, Mapping):
                continue
            instructions = _html_text(
                _first(step, "step", "instructions", "description", "step_description", "text")
            )
            title_text = _first(step, "title", "name", "step_title", "section")
            if not title_text and instructions:
                title_text = instructions[:80]
            parsed_steps.append(
                {
                    "step_id": _first(step, "id", "step_id", "guid")
                    or f"{protocol_id}_step_{ordinal}",
                    "ordinal": ordinal,
                    "title": title_text,
                    "instructions": instructions,
                    "duration": _duration(_first(step, "duration", "time", "duration_text")),
                    "reagents": _reagents(step),
                }
            )
        now = _now()
        state = _state(self.db_path)
        state["protocols"][protocol_id] = {
            "protocol_id": protocol_id,
            "title": title,
            "doi": doi,
            "version": _first(protocol, "version", "version_id", "v"),
            "url": url or _first(protocol, "url", "link"),
            "license": _first(protocol, "license", "license_name"),
            "fetched_at": now,
            "raw_json": json.dumps(payload, ensure_ascii=False),
        }
        state["steps"][protocol_id] = parsed_steps
        return {"protocol_id": protocol_id, "title": title, "steps": len(parsed_steps)}

    def import_protocol(self, protocol_id: str) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError(
                "protocols.io client 未配置：设置 SCIPAL_PROTOCOLS_IO_TOKEN 后重试"
            )
        fetch = getattr(self.client, "fetch_protocol", None)
        if fetch is None:
            raise RuntimeError("client does not support fetch_protocol")
        normalized = _normalize_protocol_id(protocol_id)
        payload = fetch(normalized)
        return self.import_payload(
            payload,
            url=f"https://www.protocols.io/view/{normalized}",
        )

    def list(
        self,
        limit: int = 50,
        offset: int = 0,
        query: str = "",
        workspace_id: str | None = None,
    ) -> list[dict[str, Any]]:
        state = _state(self.db_path)
        text = str(query or "").strip().lower()
        rows = []
        for protocol in state["protocols"].values():
            if workspace_id and protocol.get("workspace_id") != workspace_id:
                continue
            if text and text not in protocol["title"].lower() and text not in protocol["doi"].lower():
                continue
            rows.append(
                {
                    "protocol_id": protocol["protocol_id"],
                    "title": protocol["title"],
                    "doi": protocol["doi"],
                    "version": protocol["version"],
                    "url": protocol["url"],
                    "fetched_at": protocol["fetched_at"],
                    "steps": len(state["steps"].get(protocol["protocol_id"], [])),
                }
            )
        rows.sort(key=lambda row: row["fetched_at"], reverse=True)
        start = max(0, offset)
        return rows[start : start + max(1, limit)]

    def count(self, query: str = "", workspace_id: str | None = None) -> int:
        return len(self.list(limit=10**9, query=query, workspace_id=workspace_id))

    def get(self, protocol_id: str, workspace_id: str | None = None) -> dict[str, Any] | None:
        state = _state(self.db_path)
        protocol = state["protocols"].get(protocol_id)
        if not protocol:
            return None
        if workspace_id and protocol.get("workspace_id") != workspace_id:
            return None
        record = dict(protocol)
        record["steps"] = [dict(step) for step in state["steps"].get(protocol_id, [])]
        record.pop("raw_json", None)
        return record

    def add_run(
        self,
        protocol_id: str,
        *,
        title: str = "",
        operator: str = "",
        run_date: str = "",
        status: str = "planned",
        result: str = "",
        notes: str = "",
        done_steps: Any = None,
    ) -> dict[str, Any]:
        run_id = "run_" + uuid.uuid4().hex[:12]
        now = _now()
        row = {
            "run_id": run_id,
            "protocol_id": protocol_id,
            "title": _text(title),
            "operator": _text(operator),
            "run_date": _text(run_date) or now[:10],
            "status": _run_status(status),
            "result": _text(result),
            "notes": _text(notes),
            "done_steps": _done_steps(done_steps),
            "created_at": now,
            "updated_at": now,
        }
        _state(self.db_path)["runs"][run_id] = row
        return dict(row)

    def list_runs(self, protocol_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = [
            _run_row(row)
            for row in _state(self.db_path)["runs"].values()
            if row["protocol_id"] == protocol_id
        ]
        rows.sort(key=lambda row: (row["run_date"], row["created_at"]), reverse=True)
        return rows[: max(1, limit)]

    def update_run(self, run_id: str, **fields: Any) -> dict[str, Any] | None:
        allowed = {"title", "operator", "run_date", "status", "result", "notes", "done_steps"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        if "status" in updates:
            updates["status"] = _run_status(updates["status"])
        if "done_steps" in updates:
            updates["done_steps"] = _done_steps(updates["done_steps"])
        if not updates:
            return None
        row = _state(self.db_path)["runs"].get(run_id)
        if not row:
            return None
        for key, value in updates.items():
            row[key] = value if key == "done_steps" else str(value)
        row["updated_at"] = _now()
        return _run_row(row)

    def delete_run(self, run_id: str) -> bool:
        return _state(self.db_path)["runs"].pop(run_id, None) is not None

    def export_markdown(self, protocol_id: str) -> str | None:
        record = self.get(protocol_id)
        if record is None:
            return None
        return render_protocol_markdown(
            record, self.list_runs(protocol_id, limit=200), protocol_id
        )

    def add_attachment(
        self, run_id: str, filename: str, content_type: str, data: bytes
    ) -> dict[str, Any]:
        state = _state(self.db_path)
        if run_id not in state["runs"]:
            raise ValueError("run not found")
        if len(data) > self.MAX_ATTACHMENT_BYTES:
            raise ValueError("file too large (max 20 MB)")
        files = state["files"].get(run_id, [])
        if sum(row["size"] for row in files) + len(data) > self.MAX_RUN_ATTACHMENT_BYTES:
            raise ValueError("run attachment quota exceeded (max 100 MB)")
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(str(filename or "file")).name)[:120]
        safe = safe or "file"
        file_id = "file_" + uuid.uuid4().hex[:12]
        folder = self.storage_root / run_id
        folder.mkdir(parents=True, exist_ok=True)
        stored_name = f"{file_id}_{safe}"
        (folder / stored_name).write_bytes(data)
        now = _now()
        row = {
            "file_id": file_id,
            "run_id": run_id,
            "filename": safe,
            "stored_name": stored_name,
            "content_type": _text(content_type),
            "size": len(data),
            "uploaded_at": now,
        }
        state["files"].setdefault(run_id, []).append(row)
        return {
            "file_id": file_id,
            "run_id": run_id,
            "filename": safe,
            "content_type": _text(content_type),
            "size": len(data),
            "uploaded_at": now,
        }

    def list_attachments(self, run_id: str) -> list[dict[str, Any]]:
        return [dict(row) for row in _state(self.db_path)["files"].get(run_id, [])]

    def attachment_path(self, run_id: str, file_id: str) -> Path | None:
        row = next(
            (
                row
                for row in _state(self.db_path)["files"].get(run_id, [])
                if row["file_id"] == file_id
            ),
            None,
        )
        if row is None:
            return None
        path = self.storage_root / run_id / row["stored_name"]
        return path if path.exists() else None

    def delete_attachment(self, run_id: str, file_id: str) -> bool:
        files = _state(self.db_path)["files"].get(run_id, [])
        row = next((row for row in files if row["file_id"] == file_id), None)
        if row is None:
            return False
        files.remove(row)
        path = self.storage_root / run_id / row["stored_name"]
        if path.exists():
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        return True

    def recent_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        state = _state(self.db_path)
        rows = []
        for row in state["runs"].values():
            protocol = state["protocols"].get(row["protocol_id"])
            rows.append(
                _run_row({**row, "protocol_title": protocol["title"] if protocol else None})
            )
        rows.sort(key=lambda row: (row["run_date"], row["created_at"]), reverse=True)
        return rows[: max(1, limit)]
