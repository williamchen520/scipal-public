"""P2.1 code index freshness tests."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from code_rag.freshness import (
    FRESH,
    STALE,
    UNVERIFIED,
    Revalidation,
    evaluate_freshness,
    needs_reindex,
)


class CodeFreshnessTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, tzinfo=timezone.utc)
        self.latest = Revalidation(
            snapshot_id="snap_1", commit_sha="abc",
            status="fresh", verified_at=self.now - timedelta(days=1),
        )

    def test_fresh_within_age(self):
        status = evaluate_freshness(
            snapshot_id="snap_1", commit_sha="abc",
            latest=self.latest, now=self.now, max_age_days=30,
        )
        self.assertEqual(status, FRESH)
        self.assertFalse(needs_reindex(status))

    def test_stale_on_age_status_or_commit_mismatch(self):
        self.assertEqual(
            evaluate_freshness(
                snapshot_id="snap_1", commit_sha="abc",
                latest=Revalidation("snap_1", "abc", "fresh", self.now - timedelta(days=31)),
                now=self.now, max_age_days=30,
            ),
            STALE,
        )
        self.assertEqual(
            evaluate_freshness(
                snapshot_id="snap_1", commit_sha="abc",
                latest=Revalidation("snap_1", "abc", "stale", self.now),
                now=self.now,
            ),
            STALE,
        )
        self.assertEqual(
            evaluate_freshness(
                snapshot_id="snap_1", commit_sha="new",
                latest=self.latest, now=self.now,
            ),
            STALE,
        )

    def test_unverified_without_revalidation(self):
        self.assertEqual(
            evaluate_freshness(
                snapshot_id="snap_1", commit_sha="abc",
                latest=None, now=self.now,
            ),
            UNVERIFIED,
        )
        self.assertTrue(needs_reindex(UNVERIFIED))

    def test_schema_and_script_contract(self):
        from pathlib import Path

        schema = Path("code_rag/schema.sql").read_text(encoding="utf-8")
        script = Path("scripts/code_freshness.py").read_text(encoding="utf-8")
        self.assertIn("code_revalidations", schema)
        self.assertIn("--mark-verified", script)
        self.assertIn("--mark-stale", script)


if __name__ == "__main__":
    unittest.main()
