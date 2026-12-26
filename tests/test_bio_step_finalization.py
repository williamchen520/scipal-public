"""Run finalization from completed steps and workspace-level run reads."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from services.experiments.bio_runs import get_bio_run
from services.provenance.analysis_manifest import build_analysis_manifest, verify_analysis_manifest
from services.runtime.bio_steps import (
    _finalize_run_if_complete,
    _merge_step_results,
    run_status_from_steps,
)


class _Result:
    def __init__(self, rows):
        self._rows = list(rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return self._rows


class _FinalizePG:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        if "SELECT status FROM bio_run_steps" in sql:
            return _Result([{"status": "completed"}, {"status": "completed"}])
        if "SELECT metrics_json FROM bio_run_steps" in sql:
            return _Result([{"metrics_json": '{"rate": 0.5}'}])
        if "SELECT artifact_refs FROM bio_run_checkpoints" in sql:
            return _Result(
                [
                    {
                        "artifact_refs": [
                            {"artifact_id": "a1", "sha256": "sha256:x", "role": "output"},
                            {"artifact_id": "a2", "sha256": "sha256:y", "role": "input"},
                        ]
                    }
                ]
            )
        if "SELECT status FROM experiment_runs" in sql:
            return _Result([{"status": "queued"}])
        return _Result([])


class _ManifestFinalizePG(_FinalizePG):
    def __init__(self):
        super().__init__()
        self.manifest = build_analysis_manifest(
            workspace_id="ws",
            run_id="run",
            tool_id="scanpy",
            tool_version="1.0.0",
            code_digest="sha256:code",
        )

    def execute(self, sql, params=()):
        if "SELECT planned_json FROM experiment_runs" in sql:
            self.calls.append((sql, params))
            return _Result([{"planned_json": json.dumps({"analysis_manifest": self.manifest})}])
        return super().execute(sql, params)


class RunStatusFromStepsTest(unittest.TestCase):
    def test_all_completed_finalizes(self):
        self.assertEqual(run_status_from_steps(["completed", "completed"]), "completed")

    def test_waiting_gate_does_not_finalize(self):
        self.assertIsNone(run_status_from_steps(["completed", "awaiting_approval"]))
        self.assertIsNone(run_status_from_steps(["pending"]))
        self.assertIsNone(run_status_from_steps([]))


class StepResultAggregationTests(unittest.TestCase):
    def test_merges_metrics_and_output_artifacts(self):
        metrics, refs = _merge_step_results(
            [
                {"metrics_json": '{"a": 1}'},
                {"metrics_json": '{"b": 2}'},
            ],
            [
                {
                    "artifact_refs": [
                        {"artifact_id": "a1", "sha256": "s1", "role": "output"},
                        {"artifact_id": "a2", "sha256": "s2", "role": "input"},
                        {"artifact_id": "a1", "sha256": "s1", "role": "output"},
                        {"artifact_id": "a3", "sha256": "s3", "role": "result"},
                    ]
                }
            ],
        )
        self.assertEqual(metrics, {"a": 1, "b": 2})
        self.assertEqual([item["artifact_id"] for item in refs], ["a1", "a3"])

    def test_finalize_writes_aggregated_metrics_and_artifacts(self):
        pg = _FinalizePG()
        self.assertTrue(_finalize_run_if_complete(pg, "ws", "run"))
        update = next(
            (params for sql, params in pg.calls if "UPDATE experiment_runs" in sql),
            None,
        )
        self.assertIsNotNone(update)
        self.assertEqual(json.loads(update[0]), {"rate": 0.5})
        self.assertEqual(
            json.loads(update[1]),
            [{"artifact_id": "a1", "sha256": "sha256:x", "role": "output"}],
        )

    def test_finalize_attaches_output_artifacts_to_analysis_manifest(self):
        pg = _ManifestFinalizePG()
        self.assertTrue(_finalize_run_if_complete(pg, "ws", "run"))
        update = next(
            (params for sql, params in pg.calls if "UPDATE experiment_runs" in sql),
            None,
        )
        self.assertIsNotNone(update)
        planned = json.loads(next(
            item for item in update if isinstance(item, str) and "analysis_manifest" in item
        ))
        manifest = planned["analysis_manifest"]
        self.assertTrue(verify_analysis_manifest(manifest))
        self.assertEqual(manifest["artifact_refs"][0]["artifact_id"], "a1")
        event = next(
            params for sql, params in pg.calls
            if "INSERT INTO experiment_run_events" in sql
        )
        payload = json.loads(event[2])
        self.assertEqual(payload["analysis_manifest_hash"], manifest["manifest_hash"])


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
