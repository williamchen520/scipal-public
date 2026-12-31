"""P1-01 regression tests: webhook SSRF boundary."""

from __future__ import annotations

import unittest
from contextlib import contextmanager
from unittest import mock

from services.review import notifications
from utils.safe_url import (
    UnsafeUrlError,
    _PinnedHTTPConnection,
    _PinnedHTTPSConnection,
    validate_public_url,
)


def _fake_getaddrinfo(ip: str, family=2, type_=1, proto=6, flags=0):
    return [(family, type_, proto, "", (ip, 443))]


class SafeUrlTests(unittest.TestCase):
    def test_private_loopback_metadata_and_reserved_rejected(self) -> None:
        for ip in (
            "127.0.0.1",
            "10.0.0.1",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.169.254",
            "::1",
            "fe80::1",
            "240.0.0.1",
            "0.0.0.0",
        ):
            with self.subTest(ip=ip), mock.patch(
                "utils.safe_url.socket.getaddrinfo",
                return_value=_fake_getaddrinfo(ip, 10 if ":" in ip else 2),
            ):
                with self.assertRaises(UnsafeUrlError):
                    validate_public_url("https://hooks.example/x")

    def test_public_https_allowed(self) -> None:
        with mock.patch(
            "utils.safe_url.socket.getaddrinfo",
            return_value=_fake_getaddrinfo("93.184.216.34"),
        ):
            self.assertEqual(
                validate_public_url("https://hooks.example/x"),
                "https://hooks.example/x",
            )

    def test_non_http_schemes_rejected(self) -> None:
        for url in ("file:///etc/passwd", "ftp://example.com/x", "gopher://x"):
            with self.subTest(url=url):
                with self.assertRaises(UnsafeUrlError):
                    validate_public_url(url)

    def test_cgnat_and_special_use_addresses_rejected(self) -> None:
        for ip in (
            "100.64.0.1",
            "::ffff:100.64.0.1",
            "fec0::1",
            "192.88.99.1",
            "2001:20::1",
            "64:ff9b::7f00:1",
            "2002:7f00:1::1",
        ):
            family = 10 if ":" in ip else 2
            with self.subTest(ip=ip), mock.patch(
                "utils.safe_url.socket.getaddrinfo",
                return_value=_fake_getaddrinfo(ip, family),
            ):
                with self.assertRaises(UnsafeUrlError):
                    validate_public_url("https://hooks.example/x")

    def test_connection_is_pinned_to_validated_ip(self) -> None:
        plain = _PinnedHTTPConnection(
            "hooks.example", 80, "93.184.216.34", timeout=1.0,
        )
        with mock.patch(
            "utils.safe_url.socket.create_connection",
            return_value=mock.Mock(),
        ) as create:
            plain.connect()
        create.assert_called_once_with(("93.184.216.34", 80), 1.0, None)

        secure = _PinnedHTTPSConnection(
            "hooks.example", 443, "93.184.216.34", timeout=1.0,
        )
        secure._context = mock.Mock()
        raw = mock.Mock()
        with mock.patch(
            "utils.safe_url.socket.create_connection",
            return_value=raw,
        ):
            secure.connect()
        secure._context.wrap_socket.assert_called_once_with(
            raw, server_hostname="hooks.example",
        )


class _FakeResponse:
    def __init__(self, status: int = 200, body: bytes = b"ok"):
        self.status = status
        self._body = body

    def read(self, size: int = -1) -> bytes:
        return self._body[:size] if size >= 0 else self._body

    def close(self) -> None:
        return None


class WebhookPostTests(unittest.TestCase):
    def test_private_webhook_never_opens_connection(self) -> None:
        with mock.patch(
            "utils.safe_url.socket.getaddrinfo",
            return_value=_fake_getaddrinfo("10.1.2.3"),
        ), mock.patch("utils.safe_url.socket.create_connection") as connect:
            with self.assertRaises(UnsafeUrlError):
                notifications._post(
                    {"url": "https://hooks.internal/x", "secret": "s3cret"},
                    {"event": "screened"},
                )
        connect.assert_not_called()

    def test_public_webhook_sends_with_secret(self) -> None:
        captured = {}

        @contextmanager
        def fake_open(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            yield _FakeResponse(200, b"ok")

        with mock.patch.object(notifications, "open_public_url", side_effect=fake_open):
            notifications._post(
                {"url": "https://hooks.example/x", "secret": "s3cret"},
                {"event": "screened"},
            )
        self.assertEqual(captured["url"], "https://hooks.example/x")
        self.assertEqual(captured["headers"]["X-SciPal-Secret"], "s3cret")
        self.assertEqual(captured["method"], "POST")
        self.assertFalse(captured["follow_redirects"])

    def test_webhook_redirect_is_not_followed(self) -> None:
        @contextmanager
        def fake_open(url, **kwargs):
            yield _FakeResponse(302, b"")

        with mock.patch.object(notifications, "open_public_url", side_effect=fake_open):
            with self.assertRaises(UnsafeUrlError):
                notifications._post(
                    {"url": "https://hooks.example/x", "secret": "s3cret"},
                    {"event": "screened"},
                )


if __name__ == "__main__":
    unittest.main()
