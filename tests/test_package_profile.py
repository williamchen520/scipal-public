"""C0 PackageProfile tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from code_rag.package_profile import build_package_profile


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class PackageProfileTest(unittest.TestCase):
    def test_python_package_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "pyproject.toml", """
[project]
name = "bio-demo"
version = "1.2.3"
    dependencies = [
        "scanpy>=1.9",
        "anndata==0.10.0",
        "typing-extensions>=4; python_version < '3.13'",
    ]

[project.scripts]
bio-demo = "bio_demo.cli:main"
""")
            _write(root, "LICENSE", "MIT License\n\nPermission is hereby granted, free of charge\n")
            _write(root, "src/bio_demo/__init__.py", """
__all__ = ["workflow", "Config"]

def workflow():
    return 1

class Config:
    pass
""")
            _write(root, "tests/test_workflow.py", "def test_ok(): pass\n")
            profile = build_package_profile(
                root, snapshot_id="snap_py", commit="abc123",
            )
            self.assertEqual(profile.package_name, "bio-demo")
            self.assertEqual(profile.version, "1.2.3")
            self.assertEqual(profile.language, "python")
            self.assertEqual(profile.snapshot_id, "snap_py")
            self.assertEqual(profile.commit, "abc123")
            self.assertEqual(
                [item["name"] for item in profile.entrypoints], ["bio-demo"],
            )
            self.assertEqual(
                [item["name"] for item in profile.public_api],
                ["Config", "workflow"],
            )
            self.assertIn(
                {"name": "scanpy", "version": "1.9", "source": "pyproject.toml"},
                profile.dependencies,
            )
            self.assertIn(
                {
                    "name": "typing-extensions",
                    "version": "4",
                    "source": "pyproject.toml",
                },
                profile.dependencies,
            )
            self.assertIn("tests/test_workflow.py", profile.tests)
            self.assertEqual(profile.license, "MIT")
            self.assertIn("pyproject.toml", [item["path"] for item in profile.manifests])
            self.assertTrue(profile.profile_digest)

    def test_r_package_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "DESCRIPTION", """Package: biodemoR
Version: 0.1.0
License: MIT
Depends: R (>= 4.1.0)
Imports: limma, edgeR
Suggests: testthat
""")
            _write(root, "NAMESPACE", "export(run)\nexport(plot_pca)\n")
            _write(root, "R/run.R", "run <- function(x) x\n")
            _write(root, "tests/testthat/test-run.R", "test_that('ok', {})\n")
            profile = build_package_profile(root, snapshot_id="snap_r", commit="def456")
            self.assertEqual(profile.package_name, "biodemoR")
            self.assertEqual(profile.version, "0.1.0")
            self.assertEqual(profile.language, "r")
            self.assertEqual(profile.license, "MIT")
            self.assertEqual(
                [item["name"] for item in profile.public_api],
                ["plot_pca", "run"],
            )
            self.assertEqual(
                [item["name"] for item in profile.dependencies],
                ["edgeR", "limma", "testthat"],
            )
            sources = {
                item["name"]: item["source"] for item in profile.dependencies
            }
            self.assertEqual(sources["limma"], "DESCRIPTION")
            self.assertEqual(sources["edgeR"], "DESCRIPTION")
            self.assertEqual(sources["testthat"], "DESCRIPTION-suggests")
            self.assertIn("tests/testthat", profile.tests)
            self.assertIn("limma", [item["name"] for item in profile.sbom["components"]])

    def test_nextflow_package_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "nextflow.config", """
manifest {
    name = 'bioflow'
    version = '0.3.0'
}
""")
            _write(root, "main.nf", """
workflow MAIN {
    println 'hello'
}

process FASTQC {
    script:
    'fastqc'
}
""")
            _write(root, "tests/test_main.nf", "workflow TEST {}\n")
            profile = build_package_profile(root, snapshot_id="snap_nf", commit="ghi789")
            self.assertEqual(profile.package_name, "bioflow")
            self.assertEqual(profile.version, "0.3.0")
            self.assertEqual(profile.language, "nextflow")
            self.assertEqual(profile.entrypoints[0]["name"], "MAIN")
            self.assertEqual(
                [item["name"] for item in profile.public_api],
                ["FASTQC", "MAIN"],
            )
            self.assertIn("tests", profile.tests)

    def test_profile_digest_binds_snapshot_and_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(root, "pyproject.toml", "[project]\nname = 'demo'\nversion = '1.0.0'\n")
            first = build_package_profile(root, snapshot_id="snap_1", commit="abc")
            second = build_package_profile(root, snapshot_id="snap_1", commit="abc")
            third = build_package_profile(root, snapshot_id="snap_2", commit="abc")
            self.assertEqual(first.profile_digest, second.profile_digest)
            self.assertNotEqual(first.profile_digest, third.profile_digest)


if __name__ == "__main__":
    unittest.main()
