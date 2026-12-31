"""K1: ToolContract model and approval routes."""

from __future__ import annotations

import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.bio import build_bio_blueprint
from services.runtime.tool_contracts import contract_hash, validate_contract


def payload():
    return {
        "tool_id": "scanpy-pbmc3k", "tool_version": "0.1.0",
        "code_digest": "sha256:" + "b" * 64, "image_digest": "sha256:" + "a" * 64,
        "entrypoint": "scripts/scanpy_pbmc3k_step.py", "license": "BSD-3-Clause",
        "params_schema": {"min_genes": {"type": "integer", "default": 200}},
        "param_meta": {"min_genes": {"critical": False, "gate_policy": "none"}},
        "critical_parameters": [], "gate_policy": {"min_genes": "none"},
        "docs_snapshot": {"tool_id": "scanpy", "doc_version": "1.12.6"},
        "known_issues": [], "failure_modes": [], "recommended_checks": [],
        "effect_class": "read_only",
        "idempotency_support": "none",
        "idempotency_key_required": False,
        "receipt_schema": {},
        "cancel_semantics": "supported",
        "compensation_supported": False,
        "external_operation_id_field": "",
    }


class ToolContractPureTest(unittest.TestCase):
    def test_hash_stable_and_sensitive(self):
        first = payload()
        second = payload()
        self.assertEqual(contract_hash(first), contract_hash(second))
        second["params_schema"]["min_genes"]["default"] = 300
        self.assertNotEqual(contract_hash(first), contract_hash(second))

    def test_required_fields(self):
        with self.assertRaises(ValueError):
            validate_contract({"tool_id": "x"})

    def test_effect_fields_are_hashed_when_declared(self):
        base = validate_contract(payload())
        self.assertEqual(base["effect_class"], "read_only")
        changed = payload()
        changed["effect_class"] = "external_side_effect"
        self.assertNotEqual(contract_hash(payload()), contract_hash(changed))

    def test_legacy_contract_hash_remains_compatible(self):
        legacy = {key: value for key, value in payload().items()
                  if key not in {"effect_class", "idempotency_support", "idempotency_key_required",
                                 "receipt_schema", "cancel_semantics", "compensation_supported",
                                 "external_operation_id_field"}}
        validated = validate_contract(legacy)
        self.assertNotIn("effect_class", validated)
        with self.assertRaises(ValueError):
            validate_contract(legacy, require_effects=True)

    def test_invalid_effect_class_rejected(self):
        changed = payload()
        changed["effect_class"] = "magic"
        with self.assertRaises(ValueError):
            validate_contract(changed)


class ToolContractRouteTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.secret_key = "test"
        self.app.register_blueprint(build_bio_blueprint(db_path="test.db"))
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = "u1"

    def test_create_list_detail(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.ToolContractRegistry") as registry:
            registry.return_value.create.return_value = {"contract_id": "tc_1", "status": "draft"}
            registry.return_value.list.return_value = [{"contract_id": "tc_1"}]
            registry.return_value.get.return_value = {"contract_id": "tc_1"}
            created = self.client.post("/api/bio/tool-contracts", json=payload())
            listed = self.client.get("/api/bio/tool-contracts")
            detail = self.client.get("/api/bio/tool-contracts/tc_1")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(detail.status_code, 200)

    def test_submit(self):
        with mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.ToolContractRegistry") as registry:
            registry.return_value.submit.return_value = {"status": "in_review"}
            response = self.client.post("/api/bio/tool-contracts/tc_1/submit")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "in_review")

    def test_create_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-contracts", json=payload())
        self.assertEqual(response.status_code, 403)

    def test_submit_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-contracts/tc_1/submit")
        self.assertEqual(response.status_code, 403)

    def test_approve_requires_human(self):
        with mock.patch("routes.bio.require_human_action", side_effect=Forbidden("human required")):
            response = self.client.post("/api/bio/tool-contracts/tc_1/approve", json={})
        self.assertEqual(response.status_code, 403)

    def test_approve_and_deprecate(self):
        with mock.patch("routes.bio.require_human_action"), \
             mock.patch("routes.bio.resolve_workspace", return_value="ws_1"), \
             mock.patch("routes.bio.ToolContractRegistry") as registry:
            registry.return_value.approve.return_value = {"status": "approved"}
            registry.return_value.deprecate.return_value = {"status": "deprecated"}
            approved = self.client.post("/api/bio/tool-contracts/tc_1/approve", json={"rationale": "reviewed"})
            deprecated = self.client.post("/api/bio/tool-contracts/tc_1/deprecate")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(deprecated.status_code, 200)


if __name__ == "__main__":
    unittest.main()
