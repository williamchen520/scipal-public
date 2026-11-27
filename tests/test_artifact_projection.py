import unittest
from pathlib import Path


class ArtifactProjectionTest(unittest.TestCase):
    def test_route_exposes_projection(self):
        source = Path("routes/artifacts.py").read_text(encoding="utf-8")
        self.assertIn("/<artifact_id>/projection", source)
        self.assertIn("artifact_detail", source)

    def test_projection_is_read_only(self):
        source = Path("services/projections/artifacts.py").read_text(encoding="utf-8")
        self.assertIn("publication_record", source)
        self.assertIn("list_revisions", source)
        self.assertNotIn("INSERT ", source)


if __name__ == "__main__":
    unittest.main()
