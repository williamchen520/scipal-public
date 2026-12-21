"""BioContextPack audit binding tests."""
from __future__ import annotations

import unittest
from unittest import mock

from services.governance.bio_context_audit import record_bio_context_used
from services.runtime.bio_context import ContextPackError, build_context_pack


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


def _pack():
    return build_context_pack(
        workspace_id="ws_1", case_id="case_1", task_id="task_1", run_id="run_1",
        stage="plan", policy_version="bio-context-v0.1", data_class="public",
        token_budget=1000, tokens_used=100, evidence_refs=["ev_1"],
        nodes=[{"node_id": "case:case_1", "layer": "semantic",
                "type": "case_context", "label": "case_1"}],
    )


class BioContextAuditTests(unittest.TestCase):
    def test_records_context_digest_and_evidence_refs(self):
        conn = _Conn()
        pack = _pack()
        with mock.patch(
            "services.governance.bio_context_audit.core_connection",
            return_value=_Context(conn),
        ):
            event_id = record_bio_context_used(
                workspace_id="ws_1", actor="agent", pack=pack,
            )
        self.assertTrue(event_id)
        insert_index = next(
            i for i, sql in enumerate(conn.sql)
            if "INSERT INTO public.audit_events" in sql
        )
        params = conn.params[insert_index]
        self.assertEqual(params[4], "bio.context.used")
        self.assertEqual(params[23], pack["context_digest"])
        self.assertIn('"ev_1"', str(params[28]))
        self.assertIn(pack["context_digest"], str(params[13]))
        self.assertEqual(params[37], "bio-context-v0.1")

    def test_invalid_pack_is_rejected(self):
        with self.assertRaises(ContextPackError):
            record_bio_context_used(
                workspace_id="ws_1", actor="agent",
                pack={"context_id": "ctx_1"},
            )

    def test_missing_workspace_returns_empty(self):
        self.assertEqual(record_bio_context_used(
            workspace_id="", actor="agent", pack=_pack(),
        ), "")


if __name__ == "__main__":
    unittest.main()
