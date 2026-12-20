"""Package Workbench bundle builder tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.build_package_workbench_bundle import build_bundle, bundle_digest


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class WorkbenchBundleTest(unittest.TestCase):
    def _package(self, root: Path) -> None:
        _write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
        _write(root, "LICENSE", "MIT License\nPermission is hereby granted, free of charge\n")
        _write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
        _write(root, "src/bio_demo/core.py", "def run():\n    return 1\n")
        _write(root, "tests/test_core.py", "def test_run():\n    assert True\n")

    def test_bundle_contains_profile_graph_rules_and_optional_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._package(root)
            bundle = build_bundle(
                root, snapshot_id="snap_1", commit="abc",
                gate={"status": "passed", "promotion_ready": True},
                diagnostics={
                    "diagnostics": [{
                        "id": "ARCH-1", "code": "architecture/boundary",
                        "severity": "warning", "message": "boundary violation",
                    }],
                },
                plan={"operation": "split"},
                compatibility={"verdict": "compatible"},
            )
        self.assertEqual(bundle["profile"]["package_name"], "bio-demo")
        self.assertTrue(bundle["graph"]["nodes"])
        self.assertEqual(bundle["rules"]["status"], "passed")
        self.assertEqual(bundle["proposal_gate"]["status"], "passed")
        self.assertTrue(bundle["architecture_diagnostics"]["available"])
        self.assertEqual(bundle["architecture_diagnostics"]["boundary_findings"], 1)
        self.assertEqual(bundle["plan"]["operation"], "split")
        self.assertEqual(bundle["compatibility"]["verdict"], "compatible")
        self.assertTrue(bundle["bundle_digest"].startswith("sha256:"))
        self.assertEqual(bundle_digest(bundle), bundle["bundle_digest"])


if __name__ == "__main__":
    unittest.main()
