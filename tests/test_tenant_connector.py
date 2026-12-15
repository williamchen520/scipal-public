"""E3 tenant connector tests."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from services.federation import connector
from services.tenancy.capabilities import AccessDenied, Principal

LINKS = [{"library_id": "lib_acme", "allowed_scopes": ["own", "main"]}]


def principal(**overrides):
    data = {
        "user_id": "u1",
        "memberships": {"acme": "owner"},
        "main_subscribed": True,
    }
    data.update(overrides)
    return Principal(**data)


class TenantConnectorTest(unittest.TestCase):
    def _issue(self, **kwargs):
        with mock.patch.object(connector.catalog, "list_links", return_value=LINKS), \
             mock.patch.object(connector.catalog, "resolve_catalog_scope", return_value="main"), \
             mock.patch.dict(os.environ, {"SCIPAL_CONNECTOR_SECRET": "test-secret"}):
            return connector.issue_connector_token(
                principal(), tenant_id="acme", library_id="lib_acme", now=1_000, **kwargs
            )

    def test_issue_and_verify(self):
        grant = self._issue(ttl_seconds=60)
        with mock.patch.dict(os.environ, {"SCIPAL_CONNECTOR_SECRET": "test-secret"}):
            claims = connector.verify_connector_token(grant.token, now=1_030)
        self.assertEqual(claims["aud"], "main")
        self.assertEqual(claims["tenant_id"], "acme")
        self.assertEqual(claims["library_id"], "lib_acme")
        self.assertEqual(claims["scopes"], ["main"])

    def test_no_tenant_permission(self):
        with self.assertRaises(AccessDenied):
            with mock.patch.dict(os.environ, {"SCIPAL_CONNECTOR_SECRET": "test-secret"}):
                connector.issue_connector_token(
                    principal(memberships={}), tenant_id="acme", library_id="lib_acme"
                )

    def test_ttl_and_scope_bounds(self):
        with self.assertRaises(connector.ConnectorError):
            self._issue(ttl_seconds=301)
        with self.assertRaises(connector.ConnectorError):
            self._issue(scopes=("tenant:other",))

    def test_link_must_allow_main(self):
        with mock.patch.object(connector.catalog, "list_links", return_value=[LINKS[0] | {"allowed_scopes": ["own"]}]), \
             mock.patch.dict(os.environ, {"SCIPAL_CONNECTOR_SECRET": "test-secret"}):
            with self.assertRaises(connector.ConnectorError):
                connector.issue_connector_token(
                    principal(), tenant_id="acme", library_id="lib_acme"
                )

    def test_expired_or_tampered_token_rejected(self):
        grant = self._issue(ttl_seconds=1)
        with mock.patch.dict(os.environ, {"SCIPAL_CONNECTOR_SECRET": "test-secret"}):
            with self.assertRaises(connector.ConnectorError):
                connector.verify_connector_token(grant.token, now=1_002)
            with self.assertRaises(connector.ConnectorError):
                connector.verify_connector_token(grant.token + "x", now=1_000)

    def test_token_has_no_dsn(self):
        grant = self._issue()
        self.assertNotIn("postgres", grant.token.lower())

    def test_client_uses_bearer_not_dsn(self):
        class Response:
            def raise_for_status(self):
                return None

            def json(self):
                return {"papers": []}

        calls = {}
        def fake_get(url, **kwargs):
            calls["url"] = url
            calls.update(kwargs)
            return Response()

        client = connector.ConnectorClient("https://main.example", "tok", http_get=fake_get)
        self.assertEqual(client.get_main("/api/papers").get("papers"), [])
        self.assertEqual(calls["url"], "https://main.example/api/papers")
        self.assertEqual(calls["headers"]["Authorization"], "Bearer tok")
        self.assertNotIn("SCIPAL_CORE_DSN", calls)


if __name__ == "__main__":
    unittest.main()
