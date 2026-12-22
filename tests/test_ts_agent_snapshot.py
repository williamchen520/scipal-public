"""TS Agent Context Snapshot store tests."""
from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from services.runtime.bio_context import build_context_pack
from services.runtime.ts_agent_context import build_context_anchor
from services.runtime.ts_agent_snapshot import (
    SnapshotError,
    build_snapshot,
    get_snapshot,
    purge_expired,
    save_snapshot,
    snapshot_ttl_days,
)


def _pair():
    pack = build_context_pack(
        workspace_id="ws_1", case_id="case_1", task_id="task_1", run_id="run_1",
        stage="code", policy_version="bio-context-v0.1", data_class="public",
        token_budget=1000, evidence_refs=["ev_1"],
        nodes=[{"node_id": "case:case_1", "layer": "semantic",
                "type": "case_context", "label": "case_1"}],
    )
    return pack, build_context_anchor(
        pack, allowed_tools=["code.search"],
    )


class _Cursor:
    def __init__(self, row=None, rowcount=0):
        self.row = row
        self.rowcount = rowcount

    def fetchone(self):
        return self.row


class _Conn:
    def __init__(self, rows=None):
        self.rows = list(rows or [])
        self.sql = []
        self.params = []
        self.committed = False

    def execute(self, sql, params=None):
        self.sql.append(sql)
        self.params.append(params)
        if "DELETE" in sql:
            return _Cursor(rowcount=2)
        if self.rows:
            return _Cursor(row=self.rows.pop(0))
        return _Cursor(row=None)

    def commit(self):
        self.committed = True


class _Context:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        return False


class TsAgentSnapshotTests(unittest.TestCase):
    def test_ttl_by_data_class_and_raw_denied(self):
        self.assertEqual(snapshot_ttl_days("public"), 30)
        self.assertEqual(snapshot_ttl_days("schema_only"), 7)
        self.assertEqual(snapshot_ttl_days("approved_data"), 1)
        self.assertEqual(snapshot_ttl_days("unknown"), 7)
        with self.assertRaises(SnapshotError):
            snapshot_ttl_days("raw")

    def test_snapshot_preserves_pack_and_anchor(self):
        pack, anchor = _pair()
        snapshot = build_snapshot(
            pack, anchor, now=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        self.assertEqual(snapshot["snapshot_json"], pack)
        self.assertEqual(snapshot["anchor_json"], anchor)
        self.assertEqual(snapshot["context_digest"], pack["context_digest"])
        self.assertEqual(snapshot["ttl_days"], 30)
        self.assertEqual(snapshot["expires_at"], "2026-01-31T00:00:00+00:00")

    def test_digest_mismatch_is_rejected(self):
        pack, anchor = _pair()
        other = build_context_pack(
            workspace_id="ws_1", case_id="case_2", stage="code",
            policy_version="bio-context-v0.1", data_class="public",
            token_budget=1000,
        )
        with self.assertRaises(SnapshotError):
            build_snapshot(other, anchor)

    def test_save_get_and_purge_use_ttl_queries(self):
        pack, anchor = _pair()
        snapshot = build_snapshot(pack, anchor)
        conn = _Conn(rows=[snapshot])
        with mock.patch(
            "services.runtime.ts_agent_snapshot.core_connection",
            return_value=_Context(conn),
        ):
            saved = save_snapshot(pack, anchor, actor="agent")
        self.assertTrue(saved)
        self.assertIn("INSERT INTO ts_agent_context_snapshots", conn.sql[0])
        self.assertEqual(conn.params[0][10], json.dumps(pack, ensure_ascii=False))
        self.assertTrue(conn.committed)

        row = dict(snapshot)
        row["snapshot_json"] = json.dumps(pack)
        row["anchor_json"] = json.dumps(anchor)
        conn2 = _Conn(rows=[row])
        with mock.patch(
            "services.runtime.ts_agent_snapshot.core_connection",
            return_value=_Context(conn2),
        ):
            loaded = get_snapshot(snapshot["snapshot_id"])
            purged = purge_expired()
        self.assertEqual(loaded["snapshot_json"], pack)
        self.assertEqual(loaded["anchor_json"], anchor)
        self.assertEqual(purged, 2)
        self.assertIn("expires_at >", conn2.sql[0])
        self.assertIn("expires_at <=", conn2.sql[1])


if __name__ == "__main__":
    unittest.main()
