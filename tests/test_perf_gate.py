from __future__ import annotations

import unittest

from scripts.perf_gate import percentile


class PerfGateTests(unittest.TestCase):
    def test_percentile(self):
        values = list(range(1, 21))
        self.assertEqual(percentile(values, 0.50), 10)
        self.assertEqual(percentile(values, 0.95), 19)

    def test_single_value(self):
        self.assertEqual(percentile([42.0], 0.95), 42.0)


if __name__ == "__main__":
    unittest.main()
