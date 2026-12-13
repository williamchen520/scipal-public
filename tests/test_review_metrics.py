"""Review metrics JSONL append."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.review.metrics import record


class ReviewMetricsTest(unittest.TestCase):
    def test_append(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "metrics.jsonl"
            with patch.dict(os.environ, {"SCIPAL_REVIEW_METRICS_PATH": str(path)}):
                record("topic", {"pass_rate": 0.5}, "generated", [], "snap_x")
            row = json.loads(path.read_text(encoding="utf-8").strip())
            self.assertEqual(row["decision"], "generated")
            self.assertEqual(row["stats"]["pass_rate"], 0.5)


if __name__ == "__main__":
    unittest.main()
