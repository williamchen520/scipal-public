"""Trusted reverse-proxy support.

Only requests whose immediate peer is configured as a trusted proxy may use the
``X-Forwarded-*`` headers.  The number of hops is explicit so a client cannot
append a forged address and win.
"""
from __future__ import annotations

import ipaddress
from typing import Iterable

from werkzeug.middleware.proxy_fix import ProxyFix


def parse_trusted_proxies(values: str | Iterable[str]) -> tuple:
    if isinstance(values, str):
        items = [part.strip() for part in values.split(",") if part.strip()]
    else:
        items = [str(part).strip() for part in values if str(part).strip()]
    networks = []
    for item in items:
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError as exc:
            raise ValueError(f"invalid trusted proxy address: {item!r}") from exc
    return tuple(networks)


class TrustedProxyFix:
    """Apply ``ProxyFix`` only when the immediate peer is trusted."""

    def __init__(self, app, *, trusted_proxies: str | Iterable[str], hops: int = 1):
        self._app = app
        self._trusted = parse_trusted_proxies(trusted_proxies)
        if hops < 1:
            raise ValueError("trusted proxy hops must be >= 1")
        self._hop_app = ProxyFix(
            app, x_for=hops, x_proto=hops, x_host=hops, x_port=hops,
        )

    def _is_trusted(self, environ) -> bool:
        peer = str(environ.get("REMOTE_ADDR") or "").strip()
        if not peer:
            return False
        try:
            address = ipaddress.ip_address(peer)
        except ValueError:
            return False
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        return any(address in network for network in self._trusted)

    def __call__(self, environ, start_response):
        if self._trusted and self._is_trusted(environ):
            return self._hop_app(environ, start_response)
        return self._app(environ, start_response)
