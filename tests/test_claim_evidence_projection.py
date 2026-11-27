import unittest
from pathlib import Path


class ClaimEvidenceProjectionTest(unittest.TestCase):
    def test_route_delegates_to_projection(self):
        source = Path("routes/claims.py").read_text(encoding="utf-8")
        self.assertIn("evidence_audit(claim_id, claim)", source)

    def test_projection_owns_checks(self):
        source = Path("services/projections/claim_evidence.py").read_text(encoding="utf-8")
        self.assertIn("has_support", source)
        self.assertIn("reanchor_candidates", source)


if __name__ == "__main__":
    unittest.main()
