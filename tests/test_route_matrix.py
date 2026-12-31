"""Route/authorization matrix consistency and debt baseline checks."""

from __future__ import annotations

import json
import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.check_route_matrix import check

ROOT = Path(__file__).resolve().parents[1]


def _write_repo(root: Path) -> None:
    (root / "docs/architecture/generated").mkdir(parents=True)
    (root / "docs/plans/authorization").mkdir(parents=True)
    (root / "docs/security").mkdir(parents=True)
    (root / "services/security").mkdir(parents=True)
    routes = [
        {"method": "POST", "rule": "/api/notes", "endpoint": "notes.notes_create"},
        {"method": "POST", "rule": "/api/auth/login", "endpoint": "tenancy.login"},
    ]
    (root / "docs/architecture/generated/routes.json").write_text(
        json.dumps({"routes": routes}), encoding="utf-8"
    )
    inventory = [
        "method,rule,endpoint,resource,action,risk,human_action,action_check,workspace_scope,guard_note",
        "POST,/api/notes,notes.notes_create,notes,write,high,True,False,True,human_action",
        "POST,/api/auth/login,tenancy.login,tenancy,write,high,True,False,True,human_action",
    ]
    (root / "docs/plans/authorization/authorization-inventory.csv").write_text(
        "\n".join(inventory) + "\n", encoding="utf-8"
    )
    policy = {
        "schema": "scipal.route_authorization.v1",
        "routes": [
            {
                "method": "POST",
                "endpoint": "notes.notes_create",
                "action": "write",
                "resource": "notes",
            },
            {
                "method": "POST",
                "endpoint": "tenancy.login",
                "action": "write",
                "resource": "tenancy",
            },
        ],
        "public_mutations": [
            {"method": "POST", "endpoint": "tenancy.login", "path": "/api/auth/login"}
        ],
    }
    (root / "services/security/route_authorization.json").write_text(
        json.dumps(policy), encoding="utf-8"
    )
    summary = {
        "total_routes": 2,
        "high_routes": 2,
        "high_with_neither": 0,
        "unknown_guard_routes": 0,
    }
    (root / "docs/plans/authorization/authorization-inventory-summary.json").write_text(
        json.dumps(summary), encoding="utf-8"
    )
    baseline = {
        "schema": "scipal.authorization_matrix_baseline.v1",
        "max": {
            "mutating_unclassified": 0,
            "high_with_neither": 0,
            "unknown_guard_routes": 0,
        },
    }
    (root / "docs/security/authorization-matrix-baseline.json").write_text(
        json.dumps(baseline), encoding="utf-8"
    )
    contract_dir = root / "contract/capabilities"
    contract_dir.mkdir(parents=True)
    (contract_dir / "demo.json").write_text(
        json.dumps(
            {
                "id": "demo",
                "routes": [
                    {"method": "POST", "endpoint": "notes.notes_create"},
                    {"method": "POST", "endpoint": "tenancy.login"},
                ],
            }
        ),
        encoding="utf-8",
    )
    coverage = {
        "schema": "scipal.capability_route_coverage_baseline.v1",
        "total_routes": 2,
        "covered_routes": 2,
        "uncovered_routes": 0,
        "uncovered_sha256": hashlib.sha256(b"").hexdigest(),
        "uncovered_ratchet": 0,
    }
    (root / "docs/security/capability-route-coverage-baseline.json").write_text(
        json.dumps(coverage), encoding="utf-8"
    )


class RouteMatrixTests(unittest.TestCase):
    def test_repo_route_matrix_passes(self) -> None:
        self.assertEqual(check(ROOT), [])

    def test_missing_inventory_row_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            path = root / "docs/architecture/generated/routes.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["routes"].append(
                {"method": "POST", "rule": "/api/extra", "endpoint": "extra.create"}
            )
            path.write_text(json.dumps(data), encoding="utf-8")
            errors = check(root)
        self.assertTrue(any("routes not in authorization inventory" in e for e in errors))

    def test_unclassified_mutating_route_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            path = root / "docs/architecture/generated/routes.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["routes"].append(
                {"method": "POST", "rule": "/api/extra", "endpoint": "extra.create"}
            )
            path.write_text(json.dumps(data), encoding="utf-8")
            inventory = root / "docs/plans/authorization/authorization-inventory.csv"
            inventory.write_text(
                inventory.read_text(encoding="utf-8")
                + "POST,/api/extra,extra.create,extra,write,high,True,False,True,human_action\n",
                encoding="utf-8",
            )
            summary = root / "docs/plans/authorization/authorization-inventory-summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "total_routes": 3,
                        "high_routes": 3,
                        "high_with_neither": 0,
                        "unknown_guard_routes": 0,
                    }
                ),
                encoding="utf-8",
            )
            errors = check(root)
        self.assertTrue(
            any("mutating routes without authorization policy" in e for e in errors)
        )

    def test_high_with_neither_cannot_exceed_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            inventory = root / "docs/plans/authorization/authorization-inventory.csv"
            text = inventory.read_text(encoding="utf-8").replace(
                "POST,/api/notes,notes.notes_create,notes,write,high,True,False,True,human_action",
                "POST,/api/notes,notes.notes_create,notes,write,high,False,False,True,unknown",
            )
            inventory.write_text(text, encoding="utf-8")
            summary = root / "docs/plans/authorization/authorization-inventory-summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "total_routes": 2,
                        "high_routes": 2,
                        "high_with_neither": 1,
                        "unknown_guard_routes": 1,
                    }
                ),
                encoding="utf-8",
            )
            errors = check(root)
        self.assertTrue(any("baseline exceeded: high_with_neither" in e for e in errors))
        self.assertTrue(any("baseline exceeded: unknown_guard_routes" in e for e in errors))

    def test_stale_summary_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            summary = root / "docs/plans/authorization/authorization-inventory-summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "total_routes": 99,
                        "high_routes": 2,
                        "high_with_neither": 0,
                        "unknown_guard_routes": 0,
                    }
                ),
                encoding="utf-8",
            )
            errors = check(root)
        self.assertTrue(any("summary total_routes is stale" in e for e in errors))

    def test_new_route_without_capability_contract_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            routes_path = root / "docs/architecture/generated/routes.json"
            routes_data = json.loads(routes_path.read_text(encoding="utf-8"))
            routes_data["routes"].append(
                {"method": "GET", "rule": "/api/extra", "endpoint": "extra.get"}
            )
            routes_path.write_text(json.dumps(routes_data), encoding="utf-8")
            inventory = root / "docs/plans/authorization/authorization-inventory.csv"
            inventory.write_text(
                inventory.read_text(encoding="utf-8")
                + "GET,/api/extra,extra.get,extra,read,low,False,False,True,action_check\n",
                encoding="utf-8",
            )
            summary = root / "docs/plans/authorization/authorization-inventory-summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "total_routes": 3,
                        "high_routes": 2,
                        "high_with_neither": 0,
                        "unknown_guard_routes": 0,
                    }
                ),
                encoding="utf-8",
            )
            errors = check(root)
        self.assertTrue(
            any("capability route coverage baseline is stale" in e for e in errors)
        )

    def _add_uncovered_get_route(self, root: Path) -> None:
        routes_path = root / "docs/architecture/generated/routes.json"
        data = json.loads(routes_path.read_text(encoding="utf-8"))
        data["routes"].append(
            {"method": "GET", "rule": "/api/extra", "endpoint": "extra.get"}
        )
        routes_path.write_text(json.dumps(data), encoding="utf-8")
        inventory = root / "docs/plans/authorization/authorization-inventory.csv"
        inventory.write_text(
            inventory.read_text(encoding="utf-8")
            + "GET,/api/extra,extra.get,extra,read,low,False,False,True,action_check\n",
            encoding="utf-8",
        )
        summary = root / "docs/plans/authorization/authorization-inventory-summary.json"
        summary.write_text(
            json.dumps(
                {
                    "total_routes": 3,
                    "high_routes": 2,
                    "high_with_neither": 0,
                    "unknown_guard_routes": 0,
                }
            ),
            encoding="utf-8",
        )

    def test_uncovered_ratchet_blocks_baseline_increase(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            self._add_uncovered_get_route(root)
            baseline = root / "docs/security/capability-route-coverage-baseline.json"
            payload = json.loads(baseline.read_text(encoding="utf-8"))
            payload.update(
                {
                    "total_routes": 3,
                    "covered_routes": 2,
                    "uncovered_routes": 1,
                    "uncovered_sha256": hashlib.sha256(
                        b"GET /api/extra extra.get"
                    ).hexdigest(),
                    "uncovered_ratchet": 0,
                }
            )
            baseline.write_text(json.dumps(payload), encoding="utf-8")
            errors = check(root)
        self.assertTrue(any("ratchet exceeded" in e for e in errors))

    def test_missing_uncovered_ratchet_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            baseline = root / "docs/security/capability-route-coverage-baseline.json"
            payload = json.loads(baseline.read_text(encoding="utf-8"))
            del payload["uncovered_ratchet"]
            baseline.write_text(json.dumps(payload), encoding="utf-8")
            errors = check(root)
        self.assertTrue(any("uncovered_ratchet" in e for e in errors))

    def test_write_baseline_requires_explicit_ratchet_raise(self) -> None:
        from scripts.check_route_matrix import main

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            self._add_uncovered_get_route(root)
            self.assertEqual(
                main(["--write-coverage-baseline", "--root", str(root)]), 1
            )
            baseline = root / "docs/security/capability-route-coverage-baseline.json"
            payload = json.loads(baseline.read_text(encoding="utf-8"))
            self.assertEqual(payload["uncovered_routes"], 0)
            self.assertEqual(payload["uncovered_ratchet"], 0)
            self.assertEqual(
                main(
                    [
                        "--write-coverage-baseline",
                        "--raise-uncovered-ratchet",
                        "--root",
                        str(root),
                    ]
                ),
                0,
            )
            payload = json.loads(baseline.read_text(encoding="utf-8"))
            self.assertEqual(payload["uncovered_routes"], 1)
            self.assertEqual(payload["uncovered_ratchet"], 1)


if __name__ == "__main__":
    unittest.main()
