"""E5 structural tenant-to-tenant deny tests."""

from __future__ import annotations

import unittest
from unittest import mock

from services.federation import catalog, connector, gateway
from services.tenancy.capabilities import AccessDenied, Principal


def tenant_principal(tenant: str):
    return Principal(
        user_id=f"u-{tenant}",
        memberships={tenant: "owner"},
        main_subscribed=True,
    )


class TenantPeerDenyTest(unittest.TestCase):
    def test_catalog_never_accepts_peer_target(self):
        for target in ("tenant:beta", "tenant:gamma", "tenant"):
            with self.assertRaises(catalog.FederationError):
                catalog.assert_star_target(target)

    def test_gateway_peer_target_rejected_for_all_pairs(self):
        for tenant, target in (("acme", "tenant:beta"), ("beta", "tenant:gamma"), ("acme", "tenant:acme")):
            with self.assertRaises(gateway.GatewayError):
                gateway.resolve_gateway_scope(tenant_principal(tenant), tenant, "own", target=target)

    def test_connector_cannot_issue_for_another_tenant(self):
        with mock.patch.dict("os.environ", {"SCIPAL_CONNECTOR_SECRET": "secret"}):
            with self.assertRaises(AccessDenied):
                connector.issue_connector_token(
                    tenant_principal("acme"), tenant_id="beta", library_id="lib_beta"
                )

    def test_peer_token_cannot_open_main(self):
        with mock.patch.object(gateway.catalog, "resolve_catalog_scope", return_value="both"), \
             mock.patch.object(gateway, "verify_connector_token", return_value={"tenant_id": "beta", "scopes": ["main"]}):
            with self.assertRaises(gateway.GatewayError):
                gateway.resolve_gateway_scope(
                    tenant_principal("acme"), "acme", "main", target="main", token="peer-token"
                )

    def test_peer_request_never_calls_reader(self):
        called = []
        gw = gateway.FederationGateway(own_reader=lambda **kwargs: called.append(kwargs))
        with self.assertRaises(gateway.GatewayError):
            gw.read(tenant_principal("acme"), "acme", "own", target="tenant:beta")
        self.assertEqual(called, [])

    def test_catalog_list_is_tenant_scoped(self):
        with mock.patch.object(catalog, "_query_links", return_value=[]):
            self.assertEqual(catalog.list_links(tenant_principal("acme"), "acme"), [])
            with self.assertRaises(AccessDenied):
                catalog.list_links(tenant_principal("acme"), "beta")


if __name__ == "__main__":
    unittest.main()
