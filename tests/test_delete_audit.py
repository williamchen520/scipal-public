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


if __name__ == "__main__":
    unittest.main()
