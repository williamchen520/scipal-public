"""Real PostgreSQL Harness E2E (explicit env-pg channel).

This module is removed from discovery when no PostgreSQL DSN is configured.
Run it with SCIPAL_CORE_DSN / SCIPAL_PG_DSN and migrated harness schema.
"""
from __future__ import annotations

import os
import unittest
import uuid

from services.db.pg_pool import harness_connection
from services.db.tenant_pilot import set_search_path
from services.harness.contracts import Snapshot, TraceEvent, TrialSpec
from services.harness.service import TrialService
from services.harness.store import HarnessStore
from tests.support.env_gate import env_gated


@env_gated(
    os.environ.get("SCIPAL_CORE_DSN") or os.environ.get("SCIPAL_PG_DSN"),
    "PostgreSQL DSN not configured",
)
class HarnessRealPGTest(unittest.TestCase):
    def setUp(self) -> None:
        suffix = uuid.uuid4().hex[:12]
        self.trial_id = f"trial_pg_{suffix}"
        self.snapshot_id = f"snap_pg_{suffix}"
        self.service = TrialService(HarnessStore())

    def tearDown(self) -> None:
        with harness_connection() as pg:
            set_search_path(pg, "harness")
            pg.execute(
                "DELETE FROM harness.runs WHERE trial_id=%s",
                (self.trial_id,),
            )
            pg.execute(
                "DELETE FROM harness.trials WHERE trial_id=%s",
                (self.trial_id,),
            )
            pg.execute(
                "DELETE FROM harness.snapshots WHERE snapshot_id=%s",
                (self.snapshot_id,),
            )

    def _seed(self) -> None:
        self.service.create_trial(TrialSpec(
            trial_id=self.trial_id,
            name="real-pg harness roundtrip",
            assertions=(
                {"name": "mapping", "kind": "range", "path": "mapping_rate", "min": 0.8},
            ),
        ))
        self.service.create_snapshot(Snapshot(
            self.snapshot_id,
            dataset_hash="sha256:real-pg-dataset",
            image_digest="sha256:real-pg-image",
        ))

    def test_trial_run_trace_roundtrip(self) -> None:
        self._seed()
        run = self.service.submit(
            self.trial_id,
            snapshot_id=self.snapshot_id,
            idempotency_key=f"idem-{self.trial_id}",
        )
        again = self.service.submit(
            self.trial_id,
            snapshot_id=self.snapshot_id,
            idempotency_key=f"idem-{self.trial_id}",
        )
        self.assertEqual(again.run_id, run.run_id)

        done = self.service.execute(
            run.run_id,
            {"mapping_rate": 0.91},
            trace=(TraceEvent(1, "tool", {"name": "local-code"}),),
        )
        self.assertEqual(done.status, "completed")
        trials = self.service.list_trials()
        self.assertIn(self.trial_id, {trial.trial_id for trial in trials})

        first_page = self.service.trace(done.run_id, after_seq=0, limit=1)
        second_page = self.service.trace(done.run_id, after_seq=1, limit=1)
        self.assertEqual(first_page[0]["seq"], 1)
        self.assertEqual(second_page[0]["seq"], 2)


if __name__ == "__main__":
    unittest.main()
