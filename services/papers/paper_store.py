"""Paper existence/filename/workspace store (PostgreSQL)."""

from __future__ import annotations

from services.db.pg_pool import main_read_connection, owner_connection
from services.papers.retention import cutoff_iso


class PaperStore:
    def __init__(self, db_path=None) -> None:
        self.db_path = db_path

    def retention_cutoff(self, days: int | None = None) -> str:
        return cutoff_iso(days)

    def exists(self, paper_id: str) -> bool:
        pg = main_read_connection()
        try:
            return bool(
                pg.execute(
                    "SELECT 1 FROM papers WHERE paper_id = %s", (paper_id,)
                ).fetchone()
            )
        finally:
            pg.close()

    def filename(self, paper_id: str):
        pg = main_read_connection()
        try:
            return pg.execute(
                "SELECT filename, license, uploaded_by FROM papers WHERE paper_id = %s", (paper_id,)
            ).fetchone()
        finally:
            pg.close()

    def delete(self, paper_id: str):
        """Delete a paper and its dependent rows/files; returns filename or None."""
        pg = owner_connection()
        try:
            row = pg.execute(
                "SELECT filename FROM papers WHERE paper_id = %s", (paper_id,)
            ).fetchone()
            if not row:
                return None
            # Child-first: no FK cascades are declared in the corpus schema.
            for table in (
                "paragraph_embeddings", "sentence_links", "sentences",
                "paragraphs", "sections", "summaries", "figures", "tables",
                "supplementary_files", "citations", "parse_provenance",
                "paper_domains", "paper_index", "paper_flags",
                "documents", "papers",
            ):
                pg.execute(f"DELETE FROM {table} WHERE paper_id = %s", (paper_id,))
            pg.execute(
                "DELETE FROM paper_links WHERE source_paper_id = %s OR target_paper_id = %s",
                (paper_id, paper_id),
            )
            pg.commit()
            return row[0] if not hasattr(row, "keys") else row["filename"]
        except Exception:
            pg.rollback()
            raise
        finally:
            pg.close()

    def assign_workspace(self, paper_id: str, workspace_id: str) -> None:
        pg = owner_connection()
        try:
            pg.execute(
                "UPDATE papers SET workspace_id = %s WHERE paper_id = %s",
                (workspace_id, paper_id),
            )
            pg.commit()
        finally:
            pg.close()

    def supplementary_counts(self) -> dict:
        pg = main_read_connection()
        try:
            rows = pg.execute(
                "SELECT paper_id, COUNT(*) AS cnt FROM supplementary_files GROUP BY paper_id"
            ).fetchall()
            return {row["paper_id"]: row["cnt"] for row in rows}
        except Exception:
            return {}
        finally:
            pg.close()

    def in_workspace(self, paper_id: str, workspace_id: str) -> bool:
        pg = main_read_connection()
        try:
            return bool(
                pg.execute(
                    "SELECT 1 FROM papers WHERE paper_id = %s AND workspace_id = %s",
                    (paper_id, workspace_id),
                ).fetchone()
            )
        finally:
            pg.close()
