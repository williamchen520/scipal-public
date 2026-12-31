"""Capability contract registry and traceability checks."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_contract_trace import check

ROOT = Path(__file__).resolve().parents[1]
AUTH_CONTRACT = ROOT / "contract/capabilities/auth.workspace_write.json"


def _contract(tests=None, implementation="services/demo.py") -> dict:
    return {
        "schema_version": 1,
        "id": "demo.capability",
        "title": "Demo capability",
        "owner": "project-owner",
        "status": "active",
        "identities": ["local_user"],
        "entrypoints": ["http"],
        "resources": ["demo"],
        "actions": ["write"],
        "invariants": [
            {
                "id": "DEMO-001",
                "statement": "demo invariant",
                "denial": "demo denial",
                "implementation": implementation,
                "tests": tests or ["tests/test_demo.py::Demo.test_ok"],
            }
        ],
        "non_goals": ["nothing else"],
        "defaults": {"auth": "fail-closed"},
        "migration": None,
    }


def _write_repo(root: Path, payload: dict | None = None, extra: list[tuple[str, dict]] | None = None) -> None:
    (root / "services").mkdir()
    (root / "services/demo.py").write_text("x = 1\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests/test_demo.py").write_text(
        "import unittest\n\n"
        "class Demo(unittest.TestCase):\n"
        "    def test_ok(self):\n"
        "        pass\n",
        encoding="utf-8",
    )
    (root / "tests/test_suites.json").write_text(
        json.dumps(
            {
                "schema": "scipal.test_suites.v1",
                "default_suite": "unit-default",
                "suites": {},
                "env_gated": [],
            }
        ),
        encoding="utf-8",
    )
    directory = root / "contract/capabilities"
    directory.mkdir(parents=True)
    (directory / "demo.json").write_text(
        json.dumps(payload or _contract()), encoding="utf-8"
    )
    for name, extra_payload in extra or []:
        (directory / name).write_text(json.dumps(extra_payload), encoding="utf-8")


class CapabilityContractRegistryTests(unittest.TestCase):
    def test_repo_contracts_are_valid(self) -> None:
        self.assertEqual(check(ROOT), [])

    def test_env_gated_test_binding_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            (root / "tests/test_suites.json").write_text(
                json.dumps(
                    {
                        "schema": "scipal.test_suites.v1",
                        "default_suite": "unit-default",
                        "suites": {},
                        "env_gated": [
                            {
                                "file": "tests/test_demo.py",
                                "class": "Demo",
                                "test": "test_ok",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            errors = check(root)
        self.assertTrue(any("env-gated" in e for e in errors))

    def _add_demo_route(self, root: Path, *, path_in_test: bool) -> None:
        payload = _contract()
        payload["routes"] = [{"method": "POST", "endpoint": "demo.write"}]
        _write_repo(root, payload)
        if path_in_test:
            (root / "tests/test_demo.py").write_text(
                "import unittest\n\n"
                "class Demo(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.client.post('/api/demo')\n",
                encoding="utf-8",
            )
        routes_dir = root / "docs/architecture/generated"
        routes_dir.mkdir(parents=True)
        (routes_dir / "routes.json").write_text(
            json.dumps(
                {
                    "routes": [
                        {"method": "POST", "rule": "/api/demo", "endpoint": "demo.write"}
                    ]
                }
            ),
            encoding="utf-8",
        )

    def test_route_evidence_present_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._add_demo_route(root, path_in_test=True)
            self.assertEqual(check(root), [])

    def test_route_evidence_accepts_fstring_and_query(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = _contract()
            payload["routes"] = [{"method": "GET", "endpoint": "demo.get"}]
            _write_repo(root, payload)
            (root / "tests/test_demo.py").write_text(
                "import unittest\n\n"
                "class Demo(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.client.get(f'/api/demo/{demo_id}?x=1')\n",
                encoding="utf-8",
            )
            routes_dir = root / "docs/architecture/generated"
            routes_dir.mkdir(parents=True)
            (routes_dir / "routes.json").write_text(
                json.dumps(
                    {
                        "routes": [
                            {
                                "method": "GET",
                                "rule": "/api/demo/<item_id>",
                                "endpoint": "demo.get",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(check(root), [])

    def test_route_evidence_gap_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._add_demo_route(root, path_in_test=False)
            errors = check(root)
        self.assertTrue(any("route evidence missing" in e for e in errors))

    def test_route_evidence_baseline_allows_gap_and_rejects_new_gap(self) -> None:
        from scripts.check_contract_trace import main

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._add_demo_route(root, path_in_test=False)
            self.assertEqual(
                main(["--write-evidence-baseline", "--root", str(root)]), 0
            )
            self.assertEqual(check(root), [])
            payload = _contract()
            payload["routes"] = [
                {"method": "POST", "endpoint": "demo.write"},
                {"method": "POST", "endpoint": "demo.extra"},
            ]
            (root / "contract/capabilities/demo.json").write_text(
                json.dumps(payload), encoding="utf-8"
            )
            routes_path = root / "docs/architecture/generated/routes.json"
            routes = json.loads(routes_path.read_text(encoding="utf-8"))
            routes["routes"].append(
                {"method": "POST", "rule": "/api/demo/extra", "endpoint": "demo.extra"}
            )
            routes_path.write_text(json.dumps(routes), encoding="utf-8")
            errors = check(root)
        self.assertTrue(any("route evidence missing" in e for e in errors))

    def test_auth_contract_maps_golden_paths(self) -> None:
        payload = json.loads(AUTH_CONTRACT.read_text(encoding="utf-8"))
        self.assertEqual(payload["id"], "auth.workspace_write")
        clause_ids = {item["id"] for item in payload["invariants"]}
        self.assertEqual(
            clause_ids,
            {
                "AUTH-001",
                "AUTH-002",
                "AUTH-003",
                "AUTH-004",
                "AUTH-005",
                "AUTH-006",
                "AUTH-007",
            },
        )
        refs = {
            ref
            for invariant in payload["invariants"]
            for ref in invariant["tests"]
        }
        self.assertIn(
            "tests/test_authorization_chain.py::AuthorizationChainTests.test_desktop_token_resolves_membership_for_writes",
            refs,
        )
        self.assertIn(
            "tests/test_authorization_chain.py::AuthorizationChainTests.test_internal_agent_membership_does_not_satisfy_human_gate",
            refs,
        )
        self.assertIn(
            "tests/test_authorization_chain.py::AuthorizationChainTests.test_switch_to_readable_workspace_allows_read_but_blocks_write",
            refs,
        )
        self.assertIn(
            "tests/test_authorization_chain.py::RealAppFactoryGoldenTests.test_create_app_workspace_switch_denies_write",
            refs,
        )

    def test_historical_contracts_map_legacy_regressions(self) -> None:
        expected = {
            "errors.public_text": (
                {"ERR-001", "ERR-002"},
                "tests/test_public_error_layer.py",
            ),
            "rate_limit.llm": (
                {"RATE-001", "RATE-002", "RATE-003", "RATE-004"},
                "tests/test_request_rate_limit.py",
            ),
            "code_api.auth": (
                {"CODEAPI-001", "CODEAPI-002", "CODEAPI-003"},
                "tests/test_code_rag_api.py",
            ),
            "llm.retry": (
                {"RETRY-001", "RETRY-002"},
                "tests/test_llm_timeout.py",
            ),
            "watch.profile_config": (
                {
                    "WATCHCFG-001",
                    "WATCHCFG-002",
                    "WATCHCFG-003",
                    "WATCHCFG-004",
                },
                "tests/test_watch_profile_cleanup.py",
            ),
            "security.csrf": (
                {"CSRF-001", "CSRF-002", "CSRF-003"},
                "tests/test_csrf.py",
            ),
            "security.human_gate": (
                {"HUMAN-001", "HUMAN-002", "HUMAN-003", "HUMAN-004"},
                "tests/test_human_action.py",
            ),
            "audit.chain": (
                {"AUDIT-001", "AUDIT-002", "AUDIT-003", "AUDIT-004", "AUDIT-005"},
                "tests/test_audit_chain.py",
            ),
            "audit.read_scope": (
                {
                    "AUDITREAD-001",
                    "AUDITREAD-002",
                    "AUDITREAD-003",
                    "AUDITREAD-004",
                    "AUDITREAD-005",
                },
                "tests/test_tenancy_routes.py",
            ),
            "audit.ledger": (
                {
                    "AUDITLEDGER-001",
                    "AUDITLEDGER-002",
                    "AUDITLEDGER-003",
                    "AUDITLEDGER-004",
                    "AUDITLEDGER-005",
                    "AUDITLEDGER-006",
                    "AUDITLEDGER-007",
                    "AUDITLEDGER-008",
                    "AUDITLEDGER-009",
                },
                "tests/test_ledger_api.py",
            ),
            "audit.queue": (
                {"AUDITQUEUE-001", "AUDITQUEUE-002", "AUDITQUEUE-003"},
                "tests/test_audit_queue_api.py",
            ),
            "audit.reports": (
                {
                    "AUDITREPORT-001",
                    "AUDITREPORT-002",
                    "AUDITREPORT-003",
                    "AUDITREPORT-004",
                    "AUDITREPORT-005",
                    "AUDITREPORT-006",
                },
                "tests/test_platform_audit_report.py",
            ),
            "projects.write": (
                {"PROJECT-001", "PROJECT-002", "PROJECT-003", "PROJECT-004"},
                "tests/test_projects_routes.py",
            ),
            "experiments.write": (
                {
                    "EXPERIMENT-001",
                    "EXPERIMENT-002",
                    "EXPERIMENT-003",
                    "EXPERIMENT-004",
                    "EXPERIMENT-005",
                },
                "tests/test_experiments_access.py",
            ),
            "protocols.write": (
                {"PROTOCOL-001", "PROTOCOL-002", "PROTOCOL-003", "PROTOCOL-004"},
                "tests/test_protocols.py",
            ),
            "code_libraries.write": (
                {"CODELIB-001", "CODELIB-002", "CODELIB-003", "CODELIB-004"},
                "tests/test_code_libraries_routes.py",
            ),
            "artifacts.write": (
                {
                    "ARTIFACT-001",
                    "ARTIFACT-002",
                    "ARTIFACT-003",
                    "ARTIFACT-004",
                    "ARTIFACT-005",
                },
                "tests/test_artifacts_ownership.py",
            ),
            "imports.write": (
                {
                    "IMPORT-001",
                    "IMPORT-002",
                    "IMPORT-003",
                    "IMPORT-004",
                    "IMPORT-005",
                    "IMPORT-006",
                    "IMPORT-007",
                },
                "tests/test_imports_write_routes.py",
            ),
            "claims.write": (
                {
                    "CLAIM-001",
                    "CLAIM-002",
                    "CLAIM-003",
                    "CLAIM-004",
                    "CLAIM-005",
                    "CLAIM-006",
                    "CLAIM-007",
                    "CLAIM-008",
                },
                "tests/test_claim_ownership.py",
            ),
            "watch.actions": (
                {
                    "WATCHACTION-001",
                    "WATCHACTION-002",
                    "WATCHACTION-003",
                    "WATCHACTION-004",
                    "WATCHACTION-005",
                },
                "tests/test_watch_tenancy.py",
            ),
            "agent_tasks.write": (
                {
                    "AGENTTASK-001",
                    "AGENTTASK-002",
                    "AGENTTASK-003",
                    "AGENTTASK-004",
                },
                "tests/test_agent_tasks.py",
            ),
            "arbitration.write": (
                {
                    "ARBITRATION-001",
                    "ARBITRATION-002",
                    "ARBITRATION-003",
                    "ARBITRATION-004",
                },
                "tests/test_arbitration_ownership.py",
            ),
            "proposal_review.write": (
                {"PROPOSAL-001", "PROPOSAL-002", "PROPOSAL-003"},
                "tests/test_proposal_review_write_routes.py",
            ),
            "review_actions.write": (
                {
                    "REVIEWACTION-001",
                    "REVIEWACTION-002",
                    "REVIEWACTION-003",
                    "REVIEWACTION-004",
                },
                "tests/test_review_actions_routes.py",
            ),
            "ingest.write": (
                {"INGEST-001", "INGEST-002", "INGEST-003", "INGEST-004"},
                "tests/test_ingest_routes.py",
            ),
            "search_downloads.write": (
                {"SEARCHDL-001", "SEARCHDL-002", "SEARCHDL-003"},
                "tests/test_papers_downloads_routes.py",
            ),
            "search.write": (
                {"SEARCH-001", "SEARCH-002", "SEARCH-003"},
                "tests/test_search_routes_hybrid.py",
            ),
            "evidence.write": (
                {"EVIDENCE-001", "EVIDENCE-002"},
                "tests/test_verify_server_evidence.py",
            ),
            "experiment_runs.write": (
                {"EXPRUN-001", "EXPRUN-002"},
                "tests/test_runs_routes.py",
            ),
            "hypotheses.write": (
                {"HYPOTHESIS-001", "HYPOTHESIS-002", "HYPOTHESIS-003"},
                "tests/test_hypotheses_write_routes.py",
            ),
            "libraries.write": (
                {"LIBRARY-001", "LIBRARY-002"},
                "tests/test_libraries_routes.py",
            ),
            "guard.write": (
                {"GUARD-001"},
                "tests/test_guard_routes.py",
            ),
            "references.write": (
                {"REFERENCES-001"},
                "tests/test_references_interchange.py",
            ),
            "reviews.cancel": (
                {"REVIEWCANCEL-001"},
                "tests/test_review_read_routes.py",
            ),
            "webhooks.write": (
                {"WEBHOOK-001"},
                "tests/test_webhook_payload_limit.py",
            ),
            "core.retrieve": (
                {"RETRIEVE-001"},
                "tests/test_core_qa_routes.py",
            ),
            "data.write": (
                {
                    "DATA-001",
                    "DATA-002",
                    "DATA-003",
                    "DATA-004",
                    "DATA-005",
                    "DATA-006",
                    "DATA-007",
                    "DATA-008",
                },
                "tests/test_data_write_routes.py",
            ),
            "review_projects.write": (
                {
                    "REVIEWPROJECT-001",
                    "REVIEWPROJECT-002",
                    "REVIEWPROJECT-003",
                    "REVIEWPROJECT-004",
                    "REVIEWPROJECT-005",
                    "REVIEWPROJECT-006",
                    "REVIEWPROJECT-007",
                    "REVIEWPROJECT-008",
                    "REVIEWPROJECT-009",
                    "REVIEWPROJECT-010",
                    "REVIEWPROJECT-011",
                },
                "tests/test_systematic_write_routes.py",
            ),
            "rag_control.write": (
                {
                    "RAGCONTROL-001",
                    "RAGCONTROL-002",
                    "RAGCONTROL-003",
                    "RAGCONTROL-004",
                    "RAGCONTROL-005",
                    "RAGCONTROL-006",
                    "RAGCONTROL-007",
                    "RAGCONTROL-008",
                    "RAGCONTROL-009",
                    "RAGCONTROL-010",
                    "RAGCONTROL-011",
                },
                "tests/test_rag_control_write_routes.py",
            ),
            "papers_actions.write": (
                {
                    "PAPERSACTIONS-001",
                    "PAPERSACTIONS-002",
                    "PAPERSACTIONS-003",
                    "PAPERSACTIONS-004",
                    "PAPERSACTIONS-005",
                    "PAPERSACTIONS-006",
                    "PAPERSACTIONS-007",
                    "PAPERSACTIONS-008",
                    "PAPERSACTIONS-009",
                    "PAPERSACTIONS-010",
                    "PAPERSACTIONS-011",
                    "PAPERSACTIONS-012",
                    "PAPERSACTIONS-013",
                    "PAPERSACTIONS-014",
                },
                "tests/test_papers_actions_write_routes.py",
            ),
            "bio.write": (
                {
                    "BIO-001",
                    "BIO-002",
                    "BIO-003",
                    "BIO-004",
                    "BIO-005",
                    "BIO-006",
                    "BIO-007",
                    "BIO-008",
                    "BIO-009",
                    "BIO-010",
                    "BIO-011",
                    "BIO-012",
                    "BIO-013",
                    "BIO-014",
                    "BIO-015",
                    "BIO-016",
                },
                "tests/test_bio_routes.py",
            ),
        }
        for contract_id, (clause_ids, test_file) in expected.items():
            path = ROOT / "contract/capabilities" / f"{contract_id}.json"
            self.assertTrue(path.is_file(), contract_id)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                {item["id"] for item in payload["invariants"]},
                clause_ids,
            )
            refs = [
                ref
                for item in payload["invariants"]
                for ref in item["tests"]
            ]
            self.assertTrue(refs, contract_id)
            self.assertTrue(any(ref.startswith(test_file) for ref in refs), contract_id)

    def test_audit_contract_maps_chain_and_anchor_regressions(self) -> None:
        payload = json.loads(
            (ROOT / "contract/capabilities/audit.chain.json").read_text(encoding="utf-8")
        )
        self.assertEqual(payload["id"], "audit.chain")
        self.assertEqual(
            {item["id"] for item in payload["invariants"]},
            {"AUDIT-001", "AUDIT-002", "AUDIT-003", "AUDIT-004", "AUDIT-005"},
        )
        refs = {
            ref
            for item in payload["invariants"]
            for ref in item["tests"]
        }
        self.assertIn(
            "tests/test_audit_event.py::AuditEventTest.test_workspace_is_required",
            refs,
        )
        self.assertIn(
            "tests/test_audit_chain.py::AuditChainTests.test_verify_rejects_tampered_row",
            refs,
        )
        self.assertIn(
            "tests/test_audit_chain_anchor.py::AuditChainAnchorTests.test_broken_chain_makes_anchor_not_ok",
            refs,
        )

    def test_missing_test_method_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(
                root,
                _contract(tests=["tests/test_demo.py::Demo.test_missing"]),
            )
            errors = check(root)
        self.assertTrue(any("test method not found" in error for error in errors))

    def test_missing_implementation_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root, _contract(implementation="services/missing.py"))
            errors = check(root)
        self.assertTrue(any("implementation file not found" in error for error in errors))

    def test_duplicate_invariant_id_is_rejected(self) -> None:
        other = _contract()
        other["id"] = "demo.other"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root, _contract(), extra=[("other.json", other)])
            errors = check(root)
        self.assertTrue(any("duplicate invariant id" in error for error in errors))

    def test_missing_required_field_is_rejected(self) -> None:
        payload = _contract()
        del payload["non_goals"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root, payload)
            errors = check(root)
        self.assertTrue(any("missing required field: non_goals" in error for error in errors))

    def test_invalid_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_repo(root)
            (root / "contract/capabilities/broken.json").write_text(
                "{not-json", encoding="utf-8"
            )
            errors = check(root)
        self.assertTrue(any("invalid JSON" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
