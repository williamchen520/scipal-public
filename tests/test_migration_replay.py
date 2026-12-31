"""Fresh-install migration order and canonical schema prerequisites."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.local_env_pg import BASE_SCHEMAS, replay_migrations

ROOT = Path(__file__).resolve().parents[1]


class MigrationReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lock = json.loads(
            (ROOT / "deploy/migrations.lock.json").read_text(encoding="utf-8")
        )
        self.ordered = replay_migrations(self.lock["migrations"])
        self.versions = [item["version"] for item in self.ordered]

    def test_all_non_base_migrations_are_kept(self) -> None:
        expected = {
            item["version"] for item in self.lock["migrations"]
            if item["version"] not in BASE_SCHEMAS
        }
        self.assertEqual(set(self.versions), expected)
        self.assertEqual(len(self.versions), len(expected))

    def test_claim_status_check_runs_before_claim_schema_move(self) -> None:
        self.assertLess(
            self.versions.index("090_claim_status_check"),
            self.versions.index("083_claims_schema_move"),
        )

    def test_corpus_schema_defines_paper_flags_for_020(self) -> None:
        text = (ROOT / "deploy/sql/scipal_corpus_schema.sql").read_text(
            encoding="utf-8"
        )
        self.assertIn("CREATE TABLE public.paper_flags", text)
        self.assertIn("PRIMARY KEY (paper_id, flag_type, source)", text)


if __name__ == "__main__":
    unittest.main()
