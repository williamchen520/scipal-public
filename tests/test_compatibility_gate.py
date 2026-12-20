"""C4 compatibility gate tests."""
from __future__ import annotations

import unittest

from code_rag.compatibility_gate import CompatibilityGate, api_diff, evaluate_compatibility
from code_rag.package_profile import PackageProfile


def profile(names, version="1.0.0", dependencies=()):
    return PackageProfile(
        package_name="demo", version=version, language="python",
        public_api=tuple(
            {"name": name, "kind": "function", "path": "demo/__init__.py"}
            for name in names
        ),
        dependencies=tuple(
            {"name": item, "version": "", "source": "pyproject.toml"}
            for item in dependencies
        ),
    )


class CompatibilityGateTest(unittest.TestCase):
    def test_api_diff_detects_added_removed_and_changed(self):
        before = profile(["run", "helper"])
        after = PackageProfile(
            package_name="demo", version="2.0.0", language="python",
            public_api=(
                {"name": "run", "kind": "class", "path": "demo/__init__.py"},
                {"name": "execute", "kind": "function", "path": "demo/__init__.py"},
            ),
        )
        diff = api_diff(before, after)
        self.assertEqual(diff["public_api_added"], ["execute"])
        self.assertEqual(diff["public_api_removed"], ["helper"])
        self.assertEqual(diff["public_api_changed"], ["run"])
        self.assertTrue(diff["breaking"])

    def test_breaking_api_is_not_promotable(self):
        result = evaluate_compatibility(
            profile(["run", "helper"]), profile(["run"]),
            tests={"suite": True}, golden={"golden": True},
        )
        self.assertEqual(result["verdict"], "breaking")
        self.assertFalse(result["promotable"])
        self.assertIn("public API removed", result["reasons"][0])

    def test_compatible_requires_tests_and_golden(self):
        before, after = profile(["run"]), profile(["run", "execute"])
        incomplete = evaluate_compatibility(before, after)
        self.assertEqual(incomplete["verdict"], "incomplete")
        no_golden = evaluate_compatibility(before, after, tests={"suite": True})
        self.assertEqual(no_golden["verdict"], "incomplete")
        compatible = evaluate_compatibility(
            before, after, tests={"suite": True}, golden={"golden": True},
        )
        self.assertEqual(compatible["verdict"], "compatible")
        self.assertTrue(compatible["promotable"])

    def test_failing_tests_or_golden_block_promotion(self):
        before, after = profile(["run"]), profile(["run"])
        failed = CompatibilityGate().evaluate(
            before, after, tests={"suite": False},
            golden={"golden": True},
        )
        self.assertEqual(failed["verdict"], "blocked")
        self.assertFalse(failed["promotable"])
        self.assertEqual(failed["tests"]["failed"], ["suite"])
        mismatch = evaluate_compatibility(
            before, after, tests={"suite": True}, golden={"golden": False},
        )
        self.assertEqual(mismatch["verdict"], "blocked")
        self.assertIn("golden", mismatch["reasons"][0])


if __name__ == "__main__":
    unittest.main()
