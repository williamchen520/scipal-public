"""M-4: runtime PyMuPDF must be on the fixed version across manifests."""

from __future__ import annotations

import re
import unittest
from pathlib import Path


class PyMuPDFVersionTests(unittest.TestCase):
    def test_runtime_manifests_share_fixed_version(self) -> None:
        runtime = re.search(
            r"(?im)^\s*PyMuPDF==([0-9][^\s#]*)", Path("requirements.txt").read_text(encoding="utf-8")
        )
        self.assertIsNotNone(runtime)
        version = runtime.group(1)
        parsed = tuple(int(part) for part in version.split(".")[:2])
        self.assertGreaterEqual(parsed, (1, 28))

        lock = Path("requirements.lock").read_text(encoding="utf-8")
        self.assertIn(f"pymupdf=={version}", lock)
        self.assertNotIn("pymupdfb==", lock)
        contract = Path("requirements-contract.txt").read_text(encoding="utf-8")
        self.assertIn(f"pymupdf=={version}", contract.lower())
        notices = Path("THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        self.assertIn(f"| PyMuPDF | {version} |", notices)


if __name__ == "__main__":
    unittest.main()
