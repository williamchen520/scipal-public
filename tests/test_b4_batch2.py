"""B4 batch 2: agentic params, secret placeholders, principal-derived operators."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from flask import Flask

from api_server_factory import AppConfig, create_app
from routes.ingest import build_ingest_blueprint
from routes.protocols import build_protocols_blueprint
from services.security.principal import Principal, set_current


class AgenticParamTests(unittest.TestCase):
    def make_client(self):
        from tests.test_core_qa_routes import make_app

        return make_app().test_client()

    def test_invalid_or_out_of_range_params_return_400(self) -> None:
        client = self.make_client()
        invalid = [
            {"max_hops": 0},
            {"max_hops": 6},
            {"max_hops": "nope"},
            {"top_paragraphs": 0},
            {"top_paragraphs": 51},
            {"top_paragraphs": "nope"},
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                response = client.post(
                    "/api/agentic/search", json={"q": "sepsis", **payload}
                )
                self.assertEqual(response.status_code, 400)
        async_invalid = client.post(
            "/api/agentic/search_async",
            json={"q": "sepsis", "max_hops": -1, "top_paragraphs": 99},
        )
        self.assertEqual(async_invalid.status_code, 400)

    def test_valid_bounds_still_work(self) -> None:
        client = self.make_client()

        class FakeAgentic:
            def __init__(self, **kwargs):
                pass

            def search(self, query, **kwargs):
                return {"query": query, **kwargs}

        with mock.patch(
            "services.search.agentic_search.AgenticSearcher", FakeAgentic
        ):
            response = client.post(
                "/api/agentic/search",
                json={"q": "sepsis", "max_hops": 1, "top_paragraphs": 1},
            )
        self.assertEqual(response.status_code, 200)


class SecretValidationTests(unittest.TestCase):
    BASE = {
        "SCIPAL_SECRET_KEY": "s" * 40,
        "SCIPAL_URL_SECRET": "u" * 32,
        "SCIPAL_AUDIT_HMAC_KEY": "a" * 40,
    }

    def test_short_or_placeholder_url_secret_rejected(self) -> None:
        for value in ("short", "replace-with-another-random"):
            with self.subTest(value=value), mock.patch.dict(
                os.environ,
                {**self.BASE, "SCIPAL_URL_SECRET": value},
                clear=False,
            ):
                with self.assertRaises(RuntimeError):
                    create_app(
                        AppConfig(
                            strict_env=False, bootstrap_tenancy=False, load_plugins=False
                        )
                    )

    def test_short_or_placeholder_audit_key_rejected(self) -> None:
        for value in ("short", "replace-with-32-byte-random"):
            with self.subTest(value=value), mock.patch.dict(
                os.environ,
                {**self.BASE, "SCIPAL_AUDIT_HMAC_KEY": value},
                clear=False,
            ):
                with self.assertRaises(RuntimeError):
                    create_app(
                        AppConfig(
                            strict_env=False, bootstrap_tenancy=False, load_plugins=False
                        )
                    )


class OperatorIdentityTests(unittest.TestCase):
    def test_protocol_actor_ignores_spoofed_header(self) -> None:
        class Service:
            def __init__(self):
                self.kwargs = None

            def get(self, protocol_id, workspace_id=None):
                return {"id": protocol_id}

            def add_run(self, protocol_id, **kwargs):
                self.kwargs = kwargs
                return {"id": "run_1"}

        service = Service()
        app = Flask(__name__)
        app.register_blueprint(
            build_protocols_blueprint(get_service=lambda: service, log=app.logger)
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        response = app.test_client().post(
            "/api/protocols/p1/runs",
            json={"title": "t"},
            headers={"X-SCIPAL-User-Id": "spoofed"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(service.kwargs["created_by"], "alice")

    def test_ingest_identity_ignores_spoofed_headers(self) -> None:
        class Service:
            def __init__(self):
                self.kwargs = None

            def start(self, pmc_ids, **kwargs):
                self.kwargs = kwargs
                return "task_1"

        service = Service()
        app = Flask(__name__)
        app.register_blueprint(
            build_ingest_blueprint(get_service=lambda: service, log=app.logger)
        )

        @app.before_request
        def _principal():
            set_current(Principal(user_id="alice", workspace_id="ws1", owner="alice"))

        with mock.patch.dict(
            os.environ, {"SCIPAL_INTERNAL_TOKEN": "internal-token"}, clear=False
        ):
            response = app.test_client().post(
                "/api/ingest",
                json={"pmc_ids": ["PMC1234567"]},
                headers={
                    "X-SCIPAL-Internal-Token": "internal-token",
                    "X-SCIPAL-User-Id": "spoofed",
                    "X-SCIPAL-Workspace-Id": "ws_other",
                },
            )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(service.kwargs["requested_by"], "alice")
        self.assertEqual(service.kwargs["workspace_id"], "ws1")


if __name__ == "__main__":
    unittest.main()
