"""W3.2 HITL timeout policy tests."""
from __future__ import annotations

import unittest

from services.scheduler.hitl_policy import (
    DEFAULT_TIMEOUT_DECISION,
    may_preauthorize,
    normalise_risk,
    queue_priority,
    should_notify,
    timeout_decision,
)


class HitlTimeoutPolicyTest(unittest.TestCase):
    def test_timeout_never_auto_approves(self):
        for risk in ("low", "medium", "high"):
            self.assertEqual(
                timeout_decision(risk, age_seconds=999, sla_seconds=10),
                "reject",
            )
        self.assertEqual(DEFAULT_TIMEOUT_DECISION, "reject")

    def test_before_sla_waits(self):
        self.assertEqual(timeout_decision("high", age_seconds=1, sla_seconds=10), "wait")

    def test_only_low_risk_preauthorized(self):
        self.assertTrue(may_preauthorize("low"))
        self.assertFalse(may_preauthorize("medium"))
        self.assertFalse(may_preauthorize("high"))

    def test_queue_priority_high_first(self):
        self.assertLess(queue_priority("high"), queue_priority("low"))

    def test_notify_after_sla(self):
        self.assertTrue(should_notify("medium", age_seconds=11, sla_seconds=10))
        self.assertFalse(should_notify("medium", age_seconds=9, sla_seconds=10))

    def test_bad_risk_rejected(self):
        with self.assertRaises(ValueError):
            normalise_risk("urgent")


if __name__ == "__main__":
    unittest.main()
