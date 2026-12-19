from __future__ import annotations

import unittest
from unittest import mock

from services.governance.code_audit import (
    record_bio_code_author_completed,
    record_code_proposal_created,
)


class _Cursor:
    def fetchone(self):
        return None


class _Conn:
    def __init__(self):
        self.sql = []
        self.params = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        self.params.append(params)
        return _Cursor()

    def commit(self):
        return None


class _Context:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        return False


class CodeAuditTest(unittest.TestCase):
    def _call(self, fn):
        conn = _Conn()
        with mock.patch(
            "services.governance.code_audit.core_connection",
            return_value=_Context(conn),
        ):
            event_id = fn()
        insert_index = next(
            index for index, sql in enumerate(conn.sql)
            if "INSERT INTO public.audit_events" in sql
        )
        return event_id, conn.params[insert_index]

    def test_proposal_event(self):
        event_id, params = self._call(lambda: record_code_proposal_created(
            workspace_id="ws_1",
            actor="u1",
            proposal={
                "proposal_id": "prop_1",
                "files": [{"path": "src/a.py", "content": "x = 1\n"}],
                "parameter_digest": "sha256:params",
            },
            task_id="task_1",
        ))
        self.assertTrue(event_id)
        self.assertEqual(params[4], "code.proposal.created")
        self.assertEqual(params[5], "succeeded")
        self.assertEqual(params[20], 2)

    def test_worker_event(self):
        event_id, params = self._call(lambda: record_bio_code_author_completed(
            workspace_id="ws_1",
            actor="worker",
            task_id="task_1",
            proposal={"proposal_id": "prop_1", "parameter_digest": "sha256:params"},
            derivation={"derivation_id": "deriv_1", "status": "candidate"},
        ))
        self.assertTrue(event_id)
        self.assertEqual(params[4], "bio_code_author.completed")
        self.assertEqual(params[20], 2)


if __name__ == "__main__":
    unittest.main()
