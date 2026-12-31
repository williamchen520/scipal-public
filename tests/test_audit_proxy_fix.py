"""P1-02 regression tests: trusted-proxy boundary for X-Forwarded-For."""

from __future__ import annotations

import unittest

from flask import Flask, request

from services.security.proxy_trust import TrustedProxyFix


class TrustedProxyFixTests(unittest.TestCase):
    def _client(self, *, hops: int = 1):
        app = Flask(__name__)

        @app.get("/whoami")
        def whoami():
            return {"remote_addr": request.remote_addr, "scheme": request.scheme}

        app.wsgi_app = TrustedProxyFix(
            app.wsgi_app, trusted_proxies="172.16.0.0/12,127.0.0.1", hops=hops,
        )
        return app.test_client()

    def test_trusted_proxy_sets_real_client_ip(self) -> None:
        client = self._client()
        response = client.get(
            "/whoami",
            headers={"X-Forwarded-For": "203.0.113.5", "X-Forwarded-Proto": "https"},
            environ_base={"REMOTE_ADDR": "172.18.0.2"},
        )
        self.assertEqual(response.get_json()["remote_addr"], "203.0.113.5")

    def test_untrusted_peer_cannot_spoof_forwarded_for(self) -> None:
        client = self._client()
        response = client.get(
            "/whoami",
            headers={"X-Forwarded-For": "203.0.113.5"},
            environ_base={"REMOTE_ADDR": "198.51.100.10"},
        )
        self.assertEqual(response.get_json()["remote_addr"], "198.51.100.10")

    def test_extra_client_supplied_hops_are_ignored(self) -> None:
        client = self._client(hops=1)
        response = client.get(
            "/whoami",
            headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.9"},
            environ_base={"REMOTE_ADDR": "172.18.0.2"},
        )
        # With one trusted hop, only the right-most (proxy-added) entry is used.
        self.assertEqual(response.get_json()["remote_addr"], "203.0.113.9")

    def test_invalid_configuration_fails(self) -> None:
        app = Flask(__name__)
        with self.assertRaises(ValueError):
            TrustedProxyFix(app.wsgi_app, trusted_proxies="not-an-ip", hops=1)
        with self.assertRaises(ValueError):
            TrustedProxyFix(app.wsgi_app, trusted_proxies="127.0.0.1", hops=0)


if __name__ == "__main__":
    unittest.main()
