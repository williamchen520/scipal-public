"""Paper existence/filename/workspace store (PostgreSQL)."""

from __future__ import annotations

from services.db.pg_pool import main_read_connection, owner_connection
from services.governance.audit import append_audit, new_event
from services.papers.retention import cutoff_iso


def _row_value(row, key: str, default: str = "") -> str:
    try:
        return str(row[key] or default)
    except (KeyError, IndexError, TypeError):
        return str(getattr(row, key, default) or default)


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

    def delete(self, paper_id: str, *, actor_id: str = "", workspace_id: str = ""):
        """Delete a paper, dependents and files; audit in the same transaction."""
        pg = owner_connection()
        try:
            row = pg.execute(
                "SELECT filename, workspace_id, uploaded_by FROM papers WHERE paper_id = %s",
                (paper_id,),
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
            append_audit(
                pg,
                new_event(
                    aggregate_type="paper",
                    aggregate_id=paper_id,
                    action="delete",
                    result="success",
                    actor_id=actor_id or "unknown",
                    workspace_id=workspace_id or _row_value(row, "workspace_id", "ws_default"),
                    before={"filename": _row_value(row, "filename"), "uploaded_by": _row_value(row, "uploaded_by")},
                    metadata={"files_removed": True},
                ),
            )
            pg.commit()
            return row[0] if not hasattr(row, "keys") else _row_value(row, "filename")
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


    def audit_events(self, paper_id: str, workspace_id: str, limit: int = 20) -> list[dict]:
        pg = main_read_connection()
        try:
            rows = pg.execute(
                "SELECT event_id, action, result, actor_id, before_json, after_json, created_at "
                "FROM public.audit_events "
                "WHERE aggregate_type = 'paper' AND aggregate_id = %s AND workspace_id = %s "
                "ORDER BY created_at DESC LIMIT %s",
                (paper_id, workspace_id, max(1, min(limit, 100))),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            pg.close()


    def _audit_where(
        self,
        workspace_id: str,
        *,
        actor: str,
        action: str,
        since: str,
        until: str,
        aggregate_type: str = "paper",
    ) -> tuple[str, list[object]]:
        clauses = ["workspace_id = %s"]
        params: list[object] = [workspace_id]
        if aggregate_type == "paper":
            clauses.append("aggregate_type = 'paper'")
        elif aggregate_type:
            clauses.append("aggregate_type = %s")
            params.append(aggregate_type)
        if actor:
            clauses.append("actor_id = %s")
            params.append(actor)
        if action:
            clauses.append("action = %s")
            params.append(action)
        if since:
            clauses.append("created_at >= %s")
            params.append(since)
        if until:
            clauses.append("created_at < %s")
            params.append(until)
        return " AND ".join(clauses), params

    def audit_query(
        self,
        workspace_id: str,
        *,
        actor: str = "",
        action: str = "",
        since: str = "",
        until: str = "",
        aggregate_type: str = "paper",
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict]:
        where, params = self._audit_where(
            workspace_id, actor=actor, action=action, since=since, until=until,
            aggregate_type=aggregate_type,
        )
        params.extend([max(1, min(limit, 200)), max(0, offset)])
        pg = main_read_connection()
        try:
            rows = pg.execute(
                "SELECT event_id, aggregate_id, action, result, actor_id, before_json, after_json, created_at "
                "FROM public.audit_events WHERE " + where +
                " ORDER BY created_at DESC LIMIT %s OFFSET %s",
                tuple(params),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            pg.close()

    def audit_page(
        self,
        workspace_id: str,
        *,
        actor: str = "",
        action: str = "",
        since: str = "",
        until: str = "",
        aggregate_type: str = "paper",
        cursor_created: str = "",
        cursor_id: str = "",
        limit: int = 50,
    ) -> tuple[list[dict], bool]:
        where, params = self._audit_where(
            workspace_id, actor=actor, action=action, since=since, until=until,
            aggregate_type=aggregate_type,
        )
        if cursor_created and cursor_id:
            where += " AND (created_at, event_id) < (%s::timestamptz, %s::uuid)"
            params.extend([cursor_created, cursor_id])
        params.append(max(1, min(limit, 200)) + 1)
        pg = main_read_connection()
        try:
            rows = pg.execute(
                "SELECT event_id, aggregate_id, action, result, actor_id, before_json, after_json, created_at "
                "FROM public.audit_events WHERE " + where +
                " ORDER BY created_at DESC, event_id DESC LIMIT %s",
                tuple(params),
            ).fetchall()
        finally:
            pg.close()
        has_more = len(rows) > limit
        return [dict(row) for row in rows[:limit]], has_more

    def audit_stats(
        self,
        workspace_id: str,
        *,
        actor: str = "",
        action: str = "",
        since: str = "",
        until: str = "",
        aggregate_type: str = "paper",
    ) -> dict:
        where, params = self._audit_where(
            workspace_id, actor=actor, action=action, since=since, until=until,
            aggregate_type=aggregate_type,
        )
        pg = main_read_connection()
        try:
            total = pg.execute(
                "SELECT count(*) AS n FROM public.audit_events WHERE " + where,
                tuple(params),
            ).fetchone()["n"]
            actions = pg.execute(
                "SELECT action, count(*) AS n FROM public.audit_events WHERE " + where +
                " GROUP BY action ORDER BY n DESC, action ASC LIMIT 20",
                tuple(params),
            ).fetchall()
            actors = pg.execute(
                "SELECT actor_id, count(*) AS n FROM public.audit_events WHERE " + where +
                " GROUP BY actor_id ORDER BY n DESC, actor_id ASC LIMIT 20",
                tuple(params),
            ).fetchall()
            days = pg.execute(
                "SELECT to_char(date_trunc('day', created_at), 'YYYY-MM-DD') AS day, count(*) AS n "
                "FROM public.audit_events WHERE " + where +
                " GROUP BY day ORDER BY day DESC LIMIT 30",
                tuple(params),
            ).fetchall()
        finally:
            pg.close()
        return {
            "total": int(total),
            "by_action": [dict(row) for row in actions],
            "by_actor": [dict(row) for row in actors],
            "by_day": [dict(row) for row in days],
        }

    def audit_export(
        self,
        workspace_id: str,
        *,
        actor: str = "",
        action: str = "",
        since: str = "",
        until: str = "",
        aggregate_type: str = "paper",
        max_rows: int = 10000,
    ) -> list[dict]:
        where, params = self._audit_where(
            workspace_id, actor=actor, action=action, since=since, until=until,
            aggregate_type=aggregate_type,
        )
        params.append(max(1, min(max_rows, 10000)))
        pg = main_read_connection()
        try:
            rows = pg.execute(
                "SELECT event_id, aggregate_id, action, result, actor_id, before_json, after_json, created_at "
                "FROM public.audit_events WHERE " + where +
                " ORDER BY created_at DESC LIMIT %s",
                tuple(params),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            pg.close()
