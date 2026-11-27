import unittest
from pathlib import Path


class ClaimProjectionBoundaryTest(unittest.TestCase):
    def test_claim_route_uses_projection(self):
        source = Path("routes/claims.py").read_text(encoding="utf-8")
        self.assertIn("claim_detail", source)

    def test_projection_owns_claim_read(self):
        source = Path("services/projections/claims.py").read_text(encoding="utf-8")
        self.assertIn("pg_read.get_claim", source)
        self.assertIn("include_anchors", source)


if __name__ == "__main__":
    unittest.main()
