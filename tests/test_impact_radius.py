"""C-04 impact radius tests."""

from __future__ import annotations

import unittest

from scripts.impact_radius import affected_routes, module_for_path, reverse_reach


class ImpactRadiusTests(unittest.TestCase):
    def test_module_for_path(self) -> None:
        self.assertEqual(module_for_path("services/foo/bar.py"), "services.foo.bar")
        self.assertEqual(module_for_path("services/foo/__init__.py"), "services.foo")
        self.assertEqual(module_for_path("docs/readme.md"), "")

    def test_reverse_reach(self) -> None:
        edges = [
            {"from": "routes.a", "to": "services.b"},
            {"from": "services.b", "to": "services.c"},
        ]
        self.assertEqual(
            reverse_reach(edges, {"services.c"}),
            {"services.c", "services.b", "routes.a"},
        )

    def test_affected_routes(self) -> None:
        routes = [
            {"rule": "/a", "source_module": "routes.a", "service_modules": ["services.b"], "tables": ["t1"]},
            {"rule": "/b", "source_module": "routes.other", "service_modules": [], "tables": []},
        ]
        found = affected_routes(routes, {"services.b"})
        self.assertEqual([route["rule"] for route in found], ["/a"])


if __name__ == "__main__":
    unittest.main()
