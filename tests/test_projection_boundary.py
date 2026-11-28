import unittest
from pathlib import Path


class ProjectionBoundaryTest(unittest.TestCase):
    def test_proposal_route_does_not_embed_sql(self):
        source = Path("routes/proposals.py").read_text(encoding="utf-8")
        self.assertNotIn("SELECT proposal_id", source)
        self.assertNotIn("core_connection", source)

    def test_projection_owns_query(self):
        source = Path("services/projections/proposals.py").read_text(encoding="utf-8")
        self.assertIn("SELECT proposal_id", source)
        self.assertIn("MAX_LIMIT", source)


if __name__ == "__main__":
    unittest.main()
