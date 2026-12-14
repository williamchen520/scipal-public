"""Frontend governance boundary."""

import unittest
from pathlib import Path

from scripts.check_frontend_boundary import main


class FrontendBoundaryTest(unittest.TestCase):
    def test_current_tree_passes(self) -> None:
        self.assertEqual(main(), 0)

    def test_rfc_exists(self) -> None:
        self.assertTrue(Path("docs/architecture/vue3-adapter-rfc.md").is_file())


if __name__ == "__main__":
    unittest.main()
