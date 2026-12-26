"""Risk-of-bias heuristic tests."""

from __future__ import annotations

import unittest

from services.review import risk_of_bias


class RiskOfBiasTests(unittest.TestCase):
    def test_low_risk_trial(self) -> None:
        rows = risk_of_bias.assess(
            "Randomized double-blind placebo-controlled trial. "
            "Overall survival was measured. The trial was registered."
        )
        mapping = {row["domain"]: row["judgement"] for row in rows}
        self.assertEqual(mapping["randomization"], "low")
        self.assertEqual(mapping["deviations"], "low")
        self.assertEqual(mapping["measurement"], "low")
        self.assertEqual(risk_of_bias.overall(rows), "low")

    def test_high_risk_observational(self) -> None:
        rows = risk_of_bias.assess(
            "Retrospective observational single-arm study with missing data and lost to follow-up."
        )
        mapping = {row["domain"]: row["judgement"] for row in rows}
        self.assertEqual(mapping["randomization"], "high")
        self.assertEqual(risk_of_bias.overall(rows), "high")



if __name__ == "__main__":
    unittest.main()
