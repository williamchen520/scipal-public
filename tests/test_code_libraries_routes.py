"""Proxy route tests for the code library UI."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from flask import Flask
from werkzeug.exceptions import Forbidden

from routes.code_libraries import build_code_libraries_blueprint
from services.runtime.canonical_json import sha256_hex


class _Response:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({"ok": True}).encode()


class _JsonResponse:
    def __init__(self, payload):
        self.payload = payload
        self.status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class _FakeLLM:
    def chat(self, system, user):
        return json.dumps({
            "summary": "adds normalize",
            "files": [{
                "path": "src/a.py",
                "content": "def normalize(x):\n    return x\n",
            }],
            "citations": ["E1"],
        })


class CodeLibraryProxyTests(unittest.TestCase):
    def setUp(self) -> None:
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(build_code_libraries_blueprint())
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = "u1"
            session["workspace_id"] = "ws1"

    def _library(self, kind="code", workspace="ws1"):
        return {"library_id": "lib_1", "kind": kind, "workspace_id": workspace}

    def test_status_proxies(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch("routes.code_libraries.urllib.request.urlopen", return_value=_Response()):
            response = self.client.get("/api/code/libraries/lib_1/status")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])

    def test_search_requires_query(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()):
            response = self.client.post("/api/code/libraries/lib_1/search", json={})
        self.assertEqual(response.status_code, 400)

    def test_rejects_non_code_library(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library(kind="docs")):
            response = self.client.get("/api/code/libraries/lib_1/status")
        self.assertEqual(response.status_code, 400)

    def test_rejects_other_workspace(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library(workspace="ws2")):
            response = self.client.get("/api/code/libraries/lib_1/status")
        self.assertEqual(response.status_code, 404)

    def test_write_rejects_other_workspace(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library(workspace="ws2")):
            response = self.client.post(
                "/api/code/libraries/lib_1/feedback", json={"verdict": "up"}
            )
        self.assertEqual(response.status_code, 404)

    def test_answer_requires_query(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()):
            response = self.client.post("/api/code/libraries/lib_1/answer", json={})
        self.assertEqual(response.status_code, 400)

    def test_answer_refuses_without_evidence(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch("routes.code_libraries.urllib.request.urlopen", return_value=_JsonResponse({"hits": []})):
            response = self.client.post(
                "/api/code/libraries/lib_1/answer", json={"query": "what?"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["answer_mode"], "refusal")
        self.assertEqual(response.get_json()["citations"], [])

    def test_feedback_proxies_payload(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch("routes.code_libraries.urllib.request.urlopen", return_value=_JsonResponse({"ok": True})) as urlopen:
            response = self.client.post(
                "/api/code/libraries/lib_1/feedback",
                json={"event_id": "evt_1", "verdict": "up", "note": "good"},
            )
        self.assertEqual(response.status_code, 200)
        request_obj = urlopen.call_args.args[0]
        self.assertIn("/libraries/lib_1/feedback", request_obj.full_url)
        self.assertIn(b'"verdict": "up"', request_obj.data or b"")

    def test_execution_create_proxies_payload(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch("routes.code_libraries.urllib.request.urlopen", return_value=_JsonResponse({"execution_id": "exec_1"})):
            response = self.client.post(
                "/api/code/libraries/lib_1/executions",
                json={"command": "python -V", "library_id": "lib_1"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["execution_id"], "exec_1")

    def test_implement_execute_requires_human_action(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch(
                 "routes.code_libraries.require_human_action",
                 side_effect=Forbidden(),
             ):
            response = self.client.post(
                "/api/code/libraries/lib_1/implement/execute",
                json={"approve": True, "proposal": {"files": []}},
            )
        self.assertEqual(response.status_code, 403)

    def test_implement_uses_local_provider_without_dsh(self) -> None:
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(
            build_code_libraries_blueprint(get_llm=lambda: _FakeLLM())
        )
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = "u1"
            session["workspace_id"] = "ws1"
        hits = [{
            "unit_id": "u1",
            "symbol_name": "normalize",
            "path": "src/a.py",
            "start_line": 1,
            "end_line": 2,
            "snippet": "def normalize(x):\n    return x",
            "ref": "v1",
            "package_version": "1.0",
        }]
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch("routes.code_libraries.urllib.request.urlopen", return_value=_JsonResponse({"hits": hits})), \
             mock.patch("routes.code_libraries.record_code_proposal_created") as audit, \
             mock.patch.dict(os.environ, {
                 "SCIPAL_BIO_CODE_PROVIDER": "",
                 "SCIPAL_DSH_ACP_COMMAND": "",
             }):
            response = client.post(
                "/api/code/libraries/lib_1/implement",
                json={"task": "add normalize", "target_paths": ["src/a.py"]},
            )
        self.assertEqual(response.status_code, 200)
        audit.assert_called_once()
        payload = response.get_json()
        self.assertEqual(payload["provider"], "local_model")
        self.assertEqual(payload["files"][0]["path"], "src/a.py")
        self.assertEqual(payload["citations"], ["E1"])

    def test_implement_execute_can_attest_derivation(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.get_library", return_value=self._library()), \
             mock.patch("routes.code_libraries.require_human_action"), \
             mock.patch("routes.code_libraries.urllib.request.urlopen", return_value=_Response()), \
             mock.patch("routes.code_libraries.CodeWorkspaceRegistry") as registry, \
             mock.patch.dict(os.environ, {
                 "SCIPAL_SANDBOX_URL": "http://sandbox",
                 "SCIPAL_SANDBOX_TOKEN": "token",
             }, clear=False):
            registry.return_value.record_test_attestation.return_value = {
                "derivation_id": "deriv_1", "test_status": "passed",
            }
            response = self.client.post(
                "/api/code/libraries/lib_1/implement/execute",
                json={
                    "approve": True,
                    "test_module": "test_proposal",
                    "derivation_id": "deriv_1",
                    "proposal": {
                        "files": [{"path": "src/a.py", "content": "x = 1\n"}],
                    },
                },
            )
        self.assertEqual(response.status_code, 200)
        registry.return_value.record_test_attestation.assert_called_once()

    def test_records_human_review_decision_in_audit_chain(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.require_human_action"), \
             mock.patch(
                 "routes.code_libraries.record_code_review_decision",
                 return_value="evt_1",
             ) as record:
            response = self.client.post(
                "/api/code/review-decisions",
                json={
                    "decision": {
                        "decision": "approved",
                        "reason": "reviewed",
                        "bundle_digest": "sha256:demo",
                    },
                    "plan": {"operation": "split"},
                },
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["event_id"], "evt_1")
        record.assert_called_once()
        call = record.call_args.kwargs
        self.assertEqual(call["workspace_id"], "ws1")
        self.assertEqual(call["actor"], "u1")
        self.assertEqual(call["plan"], {"operation": "split"})

    def test_review_decision_rejects_invalid_decision(self) -> None:
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.require_human_action"):
            response = self.client.post(
                "/api/code/review-decisions",
                json={"decision": {"decision": "maybe"}},
            )
        self.assertEqual(response.status_code, 400)

    def test_review_decision_verifies_bundle_digest(self) -> None:
        bundle = {
            "profile": {"package_name": "bio-demo"},
            "plan": {"operation": "split"},
        }
        digest = "sha256:" + sha256_hex(bundle)
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.require_human_action"), \
             mock.patch(
                 "routes.code_libraries.record_code_review_decision",
                 return_value="evt_1",
             ) as record:
            response = self.client.post(
                "/api/code/review-decisions",
                json={
                    "decision": {"decision": "approved", "bundle_digest": digest},
                    "bundle": bundle,
                },
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            record.call_args.kwargs["decision"]["bundle_digest"], digest,
        )
        self.assertEqual(record.call_args.kwargs["plan"], {"operation": "split"})
        with mock.patch("routes.code_libraries.resolve_workspace", return_value="ws1"), \
             mock.patch("routes.code_libraries.authorize", return_value=True), \
             mock.patch("routes.code_libraries.require_human_action"):
            mismatch = self.client.post(
                "/api/code/review-decisions",
                json={
                    "decision": {
                        "decision": "approved", "bundle_digest": "sha256:bad",
                    },
                    "bundle": bundle,
                },
            )
        self.assertEqual(mismatch.status_code, 409)


if __name__ == "__main__":
    unittest.main()
