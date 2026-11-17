from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from services.audit import queue


class AuditQueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("SCIPAL_AUDIT_QUEUE_PATH")
        os.environ["SCIPAL_AUDIT_QUEUE_PATH"] = str(Path(self.tmp.name) / "q.jsonl")

    def tearDown(self):
        if self.old is None:
            os.environ.pop("SCIPAL_AUDIT_QUEUE_PATH", None)
        else:
            os.environ["SCIPAL_AUDIT_QUEUE_PATH"] = self.old
        self.tmp.cleanup()

    def test_clean_audit_not_queued(self):
        event = queue.enqueue(audit={"coverage": {"status": "covered", "facet_status": "covered", "provenance_complete": True}})
        self.assertIsNone(event)

    def test_facet_partial_queued(self):
        event = queue.enqueue(audit={"audit_id": "a", "query": "q", "coverage": {"facet_status": "partial", "provenance_complete": True}})
        self.assertIn("facet_partial", event["reasons"])
        self.assertEqual(queue.list_events()[-1]["queue_id"], event["queue_id"])

    def test_verification_failed_queued(self):
        event = queue.enqueue(
            audit={"query": "q", "coverage": {}},
            claim_audit={"status": "covered", "claims_total": 1, "verification_ok": False},
            source="qa",
        )
        self.assertIn("verification_failed", event["reasons"])


if __name__ == "__main__":
    unittest.main()
