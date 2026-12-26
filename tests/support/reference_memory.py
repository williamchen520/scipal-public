"""In-memory ReferenceLibrary for tests."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


_LIBRARIES: dict[str, dict[str, dict[str, Any]]] = {}


class MemoryReferenceLibrary:
    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(Path(db_path))

    def _rows(self) -> dict[str, dict[str, Any]]:
        return _LIBRARIES.setdefault(self._db_path, {})

    def ensure_schema(self) -> None:
        self._rows()

    def import_references(
        self, references: Iterable[Any], *, source: str = "ris"
    ) -> dict[str, int]:
        rows = self._rows()
        added = skipped = 0
        for reference in references:
            doi = _clean(getattr(reference, "doi", "") or _dict(reference).get("doi"))
            title = _clean(getattr(reference, "title", "") or _dict(reference).get("title"))
            if not doi and not title:
                skipped += 1
                continue
            key = doi.lower() if doi else f"title:{title.lower()}|{_year(reference)}"
            reference_id = "ref_" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
            if reference_id in rows:
                skipped += 1
                continue
            rows[reference_id] = {
                "reference_id": reference_id,
                "doi": doi,
                "title": title,
                "authors": _authors(reference),
                "journal": _clean(
                    getattr(reference, "journal", "") or _dict(reference).get("journal")
                ),
                "year": _year(reference),
                "abstract": _clean(
                    getattr(reference, "abstract", "") or _dict(reference).get("abstract")
                ),
                "source": source,
                "created_at": _now(),
            }
            added += 1
        return {"added": added, "skipped": skipped}

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = sorted(
            self._rows().values(), key=lambda row: row["created_at"], reverse=True
        )
        return [dict(row) for row in rows[: max(1, limit)]]

    def count(self) -> int:
        return len(self._rows())


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _clean(value: Any) -> str:
    return str(value or "").strip()


def _authors(reference: Any) -> str:
    authors = getattr(reference, "authors", None) or _dict(reference).get("authors") or ""
    if isinstance(authors, (list, tuple)):
        return "; ".join(str(item) for item in authors if item)
    return str(authors)


def _year(reference: Any) -> str:
    year = getattr(reference, "year", None) or _dict(reference).get("year") or ""
    return str(year)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
