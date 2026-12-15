"""K5.2: L1 sensitivity result normalization."""

from __future__ import annotations

import unittest

from services.runtime.validation_sensitivity import SensitivityError, normalize_sensitivity


class SensitivityTest(unittest.TestCase):
    def test_changed_metrics_mark_sensitive(self):
        result = normalize_sensitivity([{
            "parameter": "max_genes", "baseline_value": 200, "variant_value": 300,
            "baseline_metrics": {"n_obs": 2638, "n_vars": 13714},
            "variant_metrics": {"n_obs": 2500, "n_vars": 13714},
        }])
        self.assertEqual(result[0]["changed_metrics"], ["n_obs"])
        self.assertTrue(result[0]["result_sensitive"])

    def test_identical_metrics_are_not_sensitive(self):
        result = normalize_sensitivity({
            "parameter": "max_genes", "baseline_metrics": {"n_obs": 1},
            "variant_metrics": {"n_obs": 1},
        })
        self.assertEqual(result[0]["changed_metrics"], [])
        self.assertFalse(result[0]["result_sensitive"])

    def test_parameter_is_required(self):
        with self.assertRaises(SensitivityError):
            normalize_sensitivity([{"baseline_metrics": {}}])


if __name__ == "__main__":
    unittest.main()
