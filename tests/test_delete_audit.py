"""Delete audit is written in the same transaction as the delete."""

import unittest
from unittest import mock

from services.papers.paper_store import PaperStore


class FakePg:
    def __init__(self):
        self.executed = []
        self.committed = False

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if sql.startswith("SELECT filename"):
            return self
        return self

    def fetchone(self):
        return {"filename": "p.pdf", "workspace_id": "ws1", "uploaded_by": "alice"}

    def commit(self):
        self.committed = True

    def rollback(self):
        pass

    def close(self):
        pass


class DeleteAuditTest(unittest.TestCase):
    def test_delete_writes_audit_event(self):
        pg = FakePg()
        with mock.patch("services.papers.paper_store.owner_connection", return_value=pg), \
             mock.patch("services.papers.paper_store.append_audit") as append:
            filename = PaperStore().delete("p1", actor_id="alice", workspace_id="ws1")
        self.assertEqual(filename, "p.pdf")
        event = append.call_args.args[1]
        self.assertEqual(event.action, "delete")
        self.assertEqual(event.actor_id, "alice")
        self.assertEqual(event.workspace_id, "ws1")
        self.assertEqual(event.aggregate_id, "p1")
        self.assertTrue(pg.committed)

    def test_audit_query_filters(self):
        class QueryPg:
            def __init__(self):
                self.params = None

            def execute(self, sql, params=None):
                self.params = params
                return self

            def fetchall(self):
                return [{"event_id": "e1", "action": "delete"}]

            def close(self):
                pass

        pg = QueryPg()
        with mock.patch("services.papers.paper_store.main_read_connection", return_value=pg):
            rows = PaperStore().audit_query(
                "ws1",
                actor="alice",
                action="delete",
                since="2026-01-01T00:00:00",
                until="2026-02-01T00:00:00",
                limit=5,
            )
        self.assertEqual(rows[0]["event_id"], "e1")
        self.assertEqual(
            pg.params,
            ("ws1", "alice", "delete", "2026-01-01T00:00:00", "2026-02-01T00:00:00", 5, 0),
        )

    def test_audit_page_uses_keyset(self):
        class PagePg:
            def __init__(self):
                self.params = None

            def execute(self, sql, params=None):
                self.params = params
                return self

            def fetchall(self):
                return []

            def close(self):
                pass

        pg = PagePg()
        with mock.patch("services.papers.paper_store.main_read_connection", return_value=pg):
            rows, has_more = PaperStore().audit_page(
                "ws1",
                cursor_created="2026-12-11T00:00:00+00:00",
                cursor_id="00000000-0000-0000-0000-000000000001",
                limit=50,
            )
        self.assertEqual(rows, [])
        self.assertFalse(has_more)
        self.assertEqual(
            pg.params,
            ("ws1", "2026-12-11T00:00:00+00:00", "00000000-0000-0000-0000-000000000001", 51),
        )

    def test_audit_query_can_read_code_review_events(self):
        class QueryPg:
            def __init__(self):
                self.sql = ""
                self.params = None

            def execute(self, sql, params=None):
                self.sql = sql
                self.params = params
                return self

            def fetchall(self):
                return []

            def close(self):
                pass

        pg = QueryPg()
        with mock.patch("services.papers.paper_store.main_read_connection", return_value=pg):
            PaperStore().audit_query(
                "ws1", action="code.review.decided", aggregate_type="code_review",
            )
        self.assertIn("aggregate_type = %s", pg.sql)
        self.assertEqual(pg.params[:2], ("ws1", "code_review"))

    def test_audit_stats(self):
        class StatsPg:
            def __init__(self):
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append(sql)
                return self

            def fetchone(self):
                return {"n": 2}

            def fetchall(self):
                return [{"action": "delete", "n": 2}]

            def close(self):
                pass

        pg = StatsPg()
        with mock.patch("services.papers.paper_store.main_read_connection", return_value=pg):
            stats = PaperStore().audit_stats("ws1", action="delete")
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["by_action"][0]["action"], "delete")
        self.assertTrue(any("GROUP BY action" in sql for sql in pg.calls))
        self.assertEqual(stats["by_day"][0]["action"], "delete")

    def test_audit_export_has_no_page_offset(self):
        class ExportPg:
            def __init__(self):
                self.params = None

            def execute(self, sql, params=None):
                self.params = params
                return self

            def fetchall(self):
                return []

            def close(self):
                pass

        pg = ExportPg()
        with mock.patch("services.papers.paper_store.main_read_connection", return_value=pg):
            PaperStore().audit_export("ws1", action="delete")
        self.assertEqual(pg.params, ("ws1", "delete", 10000))

    def test_audit_stats_filters_workspace(self):
        class StatsPg:
            def __init__(self):
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append(params)
                return self

            def fetchone(self):
                return {"n": 0}

            def fetchall(self):
                return []

            def close(self):
                pass

        pg = StatsPg()
        with mock.patch("services.papers.paper_store.main_read_connection", return_value=pg):
            PaperStore().audit_stats("ws1", action="delete")
        self.assertEqual(pg.calls[0], ("ws1", "delete"))


if __name__ == "__main__":
    unittest.main()
