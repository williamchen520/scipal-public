"""PostgreSQL-only database writer for parsed papers.

SQLite mirrors and the legacy SQLite insertion path have been removed.
"""
from __future__ import annotations

from typing import Any, Dict, List

from config.settings import DATABASE_PATH
from services.papers import pg_writes as paper_pg_writes


class DatabaseWriter:
    """Write parsed papers and supplementary files through PostgreSQL."""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or DATABASE_PATH

    def insert_paper(self, parsed_result: Dict[str, Any]) -> bool:
        if not paper_pg_writes.enabled():
            raise paper_pg_writes.PaperWriteError(
                "SCIPAL_PAPER_WRITE_BACKEND=postgres is required"
            )
        if not paper_pg_writes.write_parsed_paper(parsed_result):
            raise paper_pg_writes.PaperWriteError("PG-only ingest failed")
        try:
            from services.papers import pg_links

            pg_links.build_links_for(parsed_result["paper_id"])
        except Exception as exc:  # noqa: BLE001 - links are post-processing
            print(f"⚠️ PG link build skipped: {exc}")
        try:
            from services.papers import library_identity

            library_identity.ensure_from_parsed(parsed_result)
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️ library identity skipped: {exc}")
        return True

    def insert_supplementary_file(self, supp_data: Dict[str, Any]) -> bool:
        return bool(paper_pg_writes.upsert_supplementary(supp_data))

    def get_supplementary_files(self, paper_id: str) -> List[Dict[str, Any]]:
        return list(paper_pg_writes.list_supplementary(paper_id))

    def delete_supplementary_file(self, supp_id: str) -> bool:
        return bool(paper_pg_writes.delete_supplementary(supp_id))

    def get_supplementary_count(self, paper_id: str) -> int:
        return len(paper_pg_writes.list_supplementary(paper_id))
