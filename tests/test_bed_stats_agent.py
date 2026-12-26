"""BED stats agent tests."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.agents.builtin import build_agent_registry
from services.agents.builtin_agents.bed_stats import BedStatsAgent


class BedStatsAgentTest(unittest.TestCase):
    def test_registered_in_builtin_registry(self):
        agent = build_agent_registry().get("bed_stats")
        self.assertIsNotNone(agent)
        self.assertEqual(agent.manifest.version, "0.1.0")

    def test_bed_stats(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regions.bed"
            path.write_text(
                "track name=test\n"
                "# comment\n"
                "chr1\t0\t10\n"
                "chr1\t5\t15\tregion_a\n"
                "chr2\t100\t130\n",
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"SCIPAL_BED_STATS_ROOT": tmp}):
                result = BedStatsAgent().execute({"path": "regions.bed"})
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.actual["format"], "bed")
        self.assertEqual(result.actual["intervals"], 3)
        self.assertEqual(result.actual["total_bp"], 50)
        self.assertEqual(result.actual["min_length"], 10)
        self.assertEqual(result.actual["max_length"], 30)
        self.assertEqual(result.actual["chromosomes"], ["chr1", "chr2"])

    def test_path_outside_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other:
            path = Path(other) / "regions.bed"
            path.write_text("chr1\t0\t10\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"SCIPAL_BED_STATS_ROOT": root}):
                with self.assertRaisesRegex(ValueError, "inside SCIPAL_BED_STATS_ROOT"):
                    BedStatsAgent().execute({"path": str(path)})

    def test_invalid_bed_interval_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.bed"
            path.write_text("chr1\t20\t10\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"SCIPAL_BED_STATS_ROOT": tmp}):
                with self.assertRaisesRegex(ValueError, "invalid interval"):
                    BedStatsAgent().execute({"path": "bad.bed"})


if __name__ == "__main__":
    unittest.main()
