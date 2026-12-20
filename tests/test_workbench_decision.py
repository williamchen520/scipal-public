"""Package Workbench decision audit bridge tests."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts.build_package_workbench_bundle import bundle_digest
from scripts.record_workbench_decision import record_decision


class WorkbenchDecisionTest(unittest.TestCase):
    def _decision(self, root: Path) -> Path:
        path = root / "decision.json"
        path.write_text(json.dumps({
            "decision": "approved",
            "reason": "reviewed",
            "package_name": "bio-demo",
            "version": "1.0.0",
            "snapshot_id": "snap_1",
            "commit": "abc123",
        }), encoding="utf-8")
        return path

    def test_records_human_decision_and_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            decision = self._decision(root)
            plan = root / "plan.json"
            plan.write_text(json.dumps({"operation": "split"}), encoding="utf-8")
            with mock.patch(
                "scripts.record_workbench_decision.record_code_review_decision",
                return_value="evt_1",
            ) as record:
                event_id = record_decision(
                    decision, workspace_id="ws_1", actor="reviewer",
                    plan_path=plan, task_id="task_1", run_id="run_1",
                )
        self.assertEqual(event_id, "evt_1")
        record.assert_called_once()
        call = record.call_args.kwargs
        self.assertEqual(call["decision"]["decision"], "approved")
        self.assertEqual(call["plan"], {"operation": "split"})

    def test_rejects_non_human_actor(self):
        with tempfile.TemporaryDirectory() as tmp:
            decision = self._decision(Path(tmp))
            with self.assertRaises(ValueError):
                record_decision(decision, workspace_id="ws_1", actor="worker")

    def test_binds_decision_to_bundle_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = {"profile": {"package_name": "bio-demo"}}
            digest = bundle_digest(bundle)
            bundle_path = root / "bundle.json"
            bundle_path.write_text(json.dumps(bundle), encoding="utf-8")
            decision_path = root / "decision.json"
            decision_path.write_text(json.dumps({
                "decision": "approved", "reason": "reviewed",
                "bundle_digest": digest,
            }), encoding="utf-8")
            with mock.patch(
                "scripts.record_workbench_decision.record_code_review_decision",
                return_value="evt_2",
            ) as record:
                self.assertEqual(record_decision(
                    decision_path, workspace_id="ws_1", actor="reviewer",
                    bundle_path=bundle_path,
                ), "evt_2")
            self.assertEqual(
                record.call_args.kwargs["decision"]["bundle_digest"], digest,
            )
            decision_path.write_text(json.dumps({
                "decision": "approved", "reason": "reviewed",
                "bundle_digest": "sha256:bad",
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                record_decision(
                    decision_path, workspace_id="ws_1", actor="reviewer",
                    bundle_path=bundle_path,
                )


if __name__ == "__main__":
    unittest.main()
