"""S5 dataset version catalog tests."""

from __future__ import annotations

import unittest

from services.evidence.dataset_versions import normalize_versions


class DatasetVersionTests(unittest.TestCase):
    def test_grouping_and_counts(self) -> None:
        rows = [
            {"snapshot": "s1", "model_version": "m1", "env_hash": "e1", "started_at": "2026-01-01"},
            {"snapshot": "s1", "model_version": "m1", "env_hash": "e1", "started_at": "2026-01-02"},
            {"snapshot": "s2", "model_version": "m1", "env_hash": "e1", "started_at": "2026-01-03"},
        ]
        versions = normalize_versions(rows)
        self.assertEqual(len(versions), 2)
        self.assertEqual(versions[0]["runs"], 2)
        self.assertEqual(versions[0]["first_seen"], "2026-01-01")
        self.assertEqual(versions[0]["last_seen"], "2026-01-02")


if __name__ == "__main__":
    unittest.main()
