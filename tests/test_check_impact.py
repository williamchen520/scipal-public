"""Impact gate tests."""

from __future__ import annotations

import unittest

from scripts.check_impact import evaluate

THRESHOLDS = {"wide_modules": 10, "wide_routes": 5, "contract_surfaces_block": ["api", "schema"], "require_label": "impact-reviewed"}


class ImpactGateTests(unittest.TestCase):
    def test_small_change_passes(self) -> None:
        impact = {"counts": {"modules": 2, "routes": 0}, "contract_surfaces": []}
        self.assertEqual(evaluate(impact, THRESHOLDS, False), ([], []))

    def test_wide_counts_only_warn(self) -> None:
        impact = {"counts": {"modules": 11, "routes": 6}, "contract_surfaces": []}
        warnings, errors = evaluate(impact, THRESHOLDS, False)
        self.assertEqual(len(warnings), 2)
        self.assertEqual(errors, [])

    def test_contract_surface_blocks_without_label(self) -> None:
        impact = {"counts": {"modules": 1, "routes": 1}, "contract_surfaces": ["api"]}
        warnings, errors = evaluate(impact, THRESHOLDS, False)
        self.assertEqual(errors, ["contract surfaces ['api'] require label impact-reviewed"])

    def test_contract_surface_passes_with_label(self) -> None:
        impact = {"counts": {"modules": 1, "routes": 1}, "contract_surfaces": ["api"]}
        self.assertEqual(evaluate(impact, THRESHOLDS, True), ([], []))


if __name__ == "__main__":
    unittest.main()
