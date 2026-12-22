"""TS Agent gateway audit tests."""
from __future__ import annotations

import unittest
from unittest import mock

from services.governance.ts_agent_audit import (
    record_ts_agent_compaction,
    record_ts_agent_session_bound,
    record_ts_agent_tool_call,
)
from services.runtime.bio_context import ContextPackError, build_context_pack
from services.runtime.ts_agent_context import build_context_anchor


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


class TsAgentAuditTests(unittest.TestCase):
    def _anchor(self):
        pack = build_context_pack(
            workspace_id="ws_1", case_id="case_1", task_id="task_1",
            run_id="run_1", stage="code", policy_version="v1",
            data_class="public", token_budget=1000, evidence_refs=["ev_1"],
            nodes=[{"node_id": "case:case_1", "layer": "semantic",
                    "type": "case_context", "label": "case_1"}],
        )
        return build_context_anchor(pack)

    def test_records_digest_and_trace_fields(self):
        conn = _Conn()
        with mock.patch(
            "services.governance.ts_agent_audit.core_connection",
            return_value=_Context(conn),
        ):
            event_id = record_ts_agent_tool_call(
                workspace_id="ws_1", actor="ts_agent", provider="ts_agent",
                tool_id="code.search", stage="code", result="succeeded",
                task_id="task_1", run_id="run_1", session_id="sess_1",
                context_digest="sha256:ctx", arguments={"query": "normalize"},
                approval_id="appr_1",
            )
        self.assertTrue(event_id)
        insert_index = next(
            i for i, sql in enumerate(conn.sql)
            if "INSERT INTO public.audit_events" in sql
        )
        params = conn.params[insert_index]
        self.assertEqual(params[4], "ts_agent.tool.called")
        self.assertEqual(params[5], "succeeded")
        self.assertEqual(params[12], "task_1")
        self.assertTrue(str(params[23]).startswith("sha256:"))
        self.assertIn("sha256:ctx", str(params[13]))
        self.assertEqual(params[32], "appr_1")

    def test_missing_workspace_returns_empty(self):
        self.assertEqual(record_ts_agent_tool_call(
            workspace_id="", actor="ts_agent", provider="ts_agent",
            tool_id="code.search", stage="code", result="succeeded",
        ), "")

    def test_binds_session_agent_version_and_context(self):
        conn = _Conn()
        with mock.patch(
            "services.governance.ts_agent_audit.core_connection",
            return_value=_Context(conn),
        ):
            event_id = record_ts_agent_session_bound(
                workspace_id="ws_1", actor="ts_agent", provider="ts_agent",
                session_id="sess_1", context_id="ctx_1",
                context_digest="sha256:ctx", agent_version="1.0.0",
                task_id="task_1", run_id="run_1",
            )
        self.assertTrue(event_id)
        insert_index = next(
            i for i, sql in enumerate(conn.sql)
            if "INSERT INTO public.audit_events" in sql
        )
        params = conn.params[insert_index]
        self.assertEqual(params[4], "ts_agent.session.bound")
        self.assertEqual(params[23], "sha256:ctx")
        self.assertIn('"agent_version": "1.0.0"', str(params[13]))
        self.assertIn('"session_id": "sess_1"', str(params[13]))

    def test_session_binding_requires_context_and_session(self):
        self.assertEqual(record_ts_agent_session_bound(
            workspace_id="ws_1", actor="ts_agent", provider="ts_agent",
            session_id="", context_id="ctx_1", context_digest="sha256:ctx",
        ), "")

    def test_records_compaction_metadata(self):
        conn = _Conn()
        anchor = self._anchor()
        with mock.patch(
            "services.governance.ts_agent_audit.core_connection",
            return_value=_Context(conn),
        ):
            event_id = record_ts_agent_compaction(
                workspace_id="ws_1", actor="ts_agent", anchor=anchor,
                agent_version="1.0.0", session_id="sess_1",
                before_tokens=5000, after_tokens=1200,
                summary_hash="sha256:summary", kept_entries=3,
                evidence_refs_present=True, approval_state_preserved=True,
            )
        self.assertTrue(event_id)
        insert_index = next(
            i for i, sql in enumerate(conn.sql)
            if "INSERT INTO public.audit_events" in sql
        )
        params = conn.params[insert_index]
        self.assertEqual(params[4], "provider.context.compacted")
        self.assertEqual(params[23], "sha256:summary")
        self.assertIn("sess_1", str(params[13]))
        self.assertIn('"approval_state_preserved": true', str(params[13]))

    def test_compaction_requires_valid_anchor_and_summary(self):
        with self.assertRaises(ContextPackError):
            record_ts_agent_compaction(
                workspace_id="ws_1", actor="ts_agent",
                anchor={"context_id": "broken"}, session_id="sess_1",
                summary_hash="sha256:summary",
            )
        with self.assertRaises(ContextPackError):
            record_ts_agent_compaction(
                workspace_id="ws_1", actor="ts_agent",
                anchor=self._anchor(),
            )


if __name__ == "__main__":
    unittest.main()
