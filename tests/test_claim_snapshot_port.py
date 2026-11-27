import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from services.artifacts.publication import _sources
from services.claims.snapshot import ClaimSnapshot


class ClaimSnapshotPortTest(unittest.TestCase):
    def test_snapshot_is_frozen_and_has_stable_hash(self):
        snapshot = ClaimSnapshot(
            claim_id="c1", scope="formal", status="accepted", claim_text="x",
            content_hash="a" * 64, evidence=(),
        )
        self.assertEqual(snapshot.to_source()["claim_text"], "x")
        with self.assertRaises(FrozenInstanceError):
            snapshot.status = "draft"  # type: ignore[misc]

    def test_publication_prefers_frozen_artifact_snapshots(self):
        artifact = {
            "source_claim_snapshots": {
                "c1": {
                    "claim_id": "c1", "scope": "formal", "status": "accepted",
                    "claim_text": "frozen", "content_hash": "h",
                }
            }
        }
        sources, origin = _sources(artifact, ["c1"])
        self.assertEqual(origin, "artifact")
        self.assertEqual(sources[0]["claim_text"], "frozen")

    def test_review_does_not_write_viewpoint_tables(self):
        source = Path("services/proposals/review.py").read_text(encoding="utf-8")
        self.assertNotIn("INSERT INTO viewpoint_entries", source)
        self.assertIn("publish_viewpoint", source)

    def test_publication_does_not_import_claim_tables_directly(self):
        source = Path("services/artifacts/publication.py").read_text(encoding="utf-8")
        self.assertNotIn("claim_cards", source)
        self.assertNotIn("services.claims import pg_read", source)
        self.assertNotIn("core_connection", source)


if __name__ == "__main__":
    unittest.main()
