"""Run finalization from completed steps and workspace-level run reads."""

from __future__ import annotations

import unittest
from unittest import mock

from services.experiments.bio_runs import get_bio_run
from services.runtime.bio_steps import run_status_from_steps


class RunStatusFromStepsTest(unittest.TestCase):
    def test_all_completed_finalizes(self):
        self.assertEqual(run_status_from_steps(["completed", "completed"]), "completed")

    def test_waiting_gate_does_not_finalize(self):
        self.assertIsNone(run_status_from_steps(["completed", "awaiting_approval"]))
        self.assertIsNone(run_status_from_steps(["pending"]))
        self.assertIsNone(run_status_from_steps([]))


class WorkspaceRunReadTest(unittest.TestCase):
    def test_run_detail_is_workspace_scoped_not_owner_scoped(self):
        row = {"run_id": "run_1", "workspace_id": "ws_1", "owner_user_id": "local-demo", "status": "queued"}
        with mock.patch("services.experiments.bio_runs.core_connection") as connection:
            pg = connection.return_value.__enter__.return_value
            result = pg.execute.return_value
            result.fetchone.return_value = row
            result.fetchall.return_value = []
            value = get_bio_run("run_1", "ws_1", "local")
        self.assertEqual(value["run_id"], "run_1")
        first_sql = pg.execute.call_args_list[0].args[0]
        self.assertNotIn("owner_user_id", first_sql)


if __name__ == "__main__":
    unittest.main()
