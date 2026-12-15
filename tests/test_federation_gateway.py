"""E4 federation gateway scope tests."""

from __future__ import annotations

import unittest
from unittest import mock

from services.federation import gateway
from services.tenancy.capabilities import Principal


def principal():
    return Principal(user_id="u1", memberships={"acme": "owner"}, main_subscribed=True)


class FederationGatewayTest(unittest.TestCase):
    def _scope(self, requested, target, scope, *, claims=None, token="tok"):
        with mock.patch.object(gateway.catalog, "resolve_catalog_scope", return_value=scope), \
             mock.patch.object(gateway, "verify_connector_token", return_value=claims or {"tenant_id": "acme", "scopes": ["main"]}):
            return gateway.resolve_gateway_scope(
                principal(), "acme", requested, target=target, token=token
            )

    def test_peer_target_is_rejected(self):
        with self.assertRaises(gateway.GatewayError):
            gateway.resolve_gateway_scope(principal(), "acme", "own", target="tenant:other")
        with self.assertRaises(gateway.GatewayError):
            gateway.resolve_gateway_scope(principal(), "acme", "own", target="both")

    def test_scope_and_target_matrix(self):
        self.assertEqual(self._scope("own", "own", "own"), "own")
        self.assertEqual(self._scope("both", "own", "both"), "both")
        self.assertEqual(self._scope("main", "main", "main"), "main")
        with self.assertRaises(gateway.GatewayError):
            self._scope("own", "main", "own")
        with self.assertRaises(gateway.GatewayError):
            self._scope("main", "own", "main")

    def test_main_requires_token_and_tenant_binding(self):
        with mock.patch.object(gateway.catalog, "resolve_catalog_scope", return_value="main"):
            with self.assertRaises(gateway.GatewayError):
                gateway.resolve_gateway_scope(principal(), "acme", "main", target="main", token="")
        with self.assertRaises(gateway.GatewayError):
            self._scope("main", "main", "main", claims={"tenant_id": "other", "scopes": ["main"]})

    def test_reader_dispatch(self):
        calls = []
        def own_reader(**kwargs):
            calls.append(("own", kwargs))
            return "own-result"
        def main_reader(**kwargs):
            calls.append(("main", kwargs))
            return "main-result"
        gw = gateway.FederationGateway(own_reader=own_reader, main_reader=main_reader)
        with mock.patch.object(gateway.catalog, "resolve_catalog_scope", return_value="both"), \
             mock.patch.object(gateway, "verify_connector_token", return_value={"tenant_id": "acme", "scopes": ["main"]}):
            self.assertEqual(gw.read(principal(), "acme", "both", target="own"), "own-result")
            self.assertEqual(gw.read(principal(), "acme", "both", target="main", token="tok"), "main-result")
        self.assertEqual(calls[0][1]["scope"], "both")
        self.assertEqual(calls[1][1]["scope"], "both")

    def test_gateway_source_has_no_dsn(self):
        from pathlib import Path
        text = Path("services/federation/gateway.py").read_text(encoding="utf-8")
        self.assertNotIn("SCIPAL_CORE_DSN", text)
        self.assertNotIn("postgresql", text)


if __name__ == "__main__":
    unittest.main()
