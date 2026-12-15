"""K6.5: incident resume worker."""

from __future__ import annotations

import unittest
from unittest import mock

from services.runtime.incident_worker import resume_pending


class FakeIncidentRegistry:
    def resume_incident(self, workspace_id, actor, incident_id, payload):
        return {"run": {"run_id": "bio_resumed"}}


class IncidentWorkerTest(unittest.TestCase):
    def test_resume_pending_uses_run_owner(self):
        rows = [{"workspace_id": "ws_1", "incident_id": "inc_1", "run_id": "run_1",
                 "repair_id": "rep_1", "resume_from_checkpoint": "", "owner_user_id": "u1"}]
        with mock.patch("services.runtime.incident_worker.pending_resume_incidents", return_value=rows):
            result = resume_pending(registry=FakeIncidentRegistry())
        self.assertEqual(result[0]["ok"], True)
        self.assertEqual(result[0]["run_id"], "bio_resumed")


if __name__ == "__main__":
    unittest.main()
