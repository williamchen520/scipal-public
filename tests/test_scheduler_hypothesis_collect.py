"""S9 hypothesis_collect task validation/tests."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from services.scheduler.worker import execute_hypothesis_collect, validate_hypothesis_collect_input


class HypothesisCollectTaskTests(unittest.TestCase):
    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            validate_hypothesis_collect_input({})
        args = validate_hypothesis_collect_input({"hypothesis_id": "h1", "query": "q", "limit": 99})
        self.assertEqual(args["limit"], 20)

    def test_execute(self) -> None:
        with patch("services.scheduler.worker.collect_hypothesis_candidates", return_value={"candidates": 3}):
            result = execute_hypothesis_collect({"hypothesis_id": "h1", "query": "q", "limit": 5})
        self.assertEqual(result["kind"], "hypothesis_collect")
        self.assertEqual(result["candidates"], 3)


if __name__ == "__main__":
    unittest.main()
