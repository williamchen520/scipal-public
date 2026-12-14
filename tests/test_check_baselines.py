"""Baselines ratchet tests."""

from __future__ import annotations

import unittest

from scripts.check_baselines import METRICS, ratchet, regressions


def metrics(**overrides):
    base = {name: 10 for name in METRICS}
    base.update(overrides)
    return base


class BaselineRatchetTests(unittest.TestCase):
    def test_regression_detected(self) -> None:
        self.assertEqual(
            regressions(metrics(cycles=11), {"metrics": metrics()}),
            ["cycles: 11 > baseline 10"],
        )

    def test_equal_or_better_passes(self) -> None:
        self.assertEqual(regressions(metrics(cycles=5, modules=9), {"metrics": metrics()}), [])

    def test_ratchet_lowers_and_refuses_worse(self) -> None:
        data = {"metrics": metrics()}
        ratchet(metrics(cycles=5), data)
        self.assertEqual(data["metrics"]["cycles"], 5)
        with self.assertRaises(ValueError):
            ratchet(metrics(cycles=6), data)

    def test_accept_worse(self) -> None:
        data = {"metrics": metrics()}
        ratchet(metrics(cycles=6), data, accept_worse=True)
        self.assertEqual(data["metrics"]["cycles"], 6)


if __name__ == "__main__":
    unittest.main()
