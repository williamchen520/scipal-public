"""S9 Phase 3 sandbox input validation."""

from __future__ import annotations

import unittest

from services.scheduler.sandbox import validate_code_input


class SandboxInputTests(unittest.TestCase):
    def test_valid_input(self) -> None:
        files, image, module, timeout = validate_code_input(
            {"files": [{"path": "test_proposal.py", "content": "x"}], "image": "scipal-app:latest"}
        )
        self.assertEqual(image, "scipal-app:latest")
        self.assertEqual(module, "test_proposal")
        self.assertEqual(timeout, 60)
        self.assertEqual(len(files), 1)

    def test_image_allowlist(self) -> None:
        with self.assertRaises(ValueError):
            validate_code_input({"files": [{"path": "x", "content": "y"}], "image": "evil:latest"})

    def test_requires_files(self) -> None:
        with self.assertRaises(ValueError):
            validate_code_input({"files": []})


if __name__ == "__main__":
    unittest.main()
