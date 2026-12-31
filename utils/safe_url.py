"""Outbound URL safety checks and pinned HTTP(S) connections.

The URL hostname is resolved once, every resolved address must be public, and
the actual socket is opened to a validated IP while TLS SNI/Host still use the
original hostname.  This closes the DNS-rebinding gap that exists when a URL is
validated and then resolved a second time by urllib/requests.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
from contextlib import contextmanager
from typing import Iterable
from urllib.parse import urljoin, urlparse, urlsplit

# ``ipaddress.is_global`` does not classify every special-use range (notably
# IPv6 site-local fec0::/10 and 192.88.99.0/24).  Keep an explicit safety list
# so a public-looking exception cannot open a path to a local service.
_BLOCKED_NETWORKS = tuple(ipaddress.ip_network(value) for value in (
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.0.0.0/24",
    "192.0.2.0/24",
    "192.88.99.0/24",
    "192.168.0.0/16",
    "198.18.0.0/15",
    "198.51.100.0/24",
    "203.0.113.0/24",
    "224.0.0.0/4",
    "240.0.0.0/4",
    "255.255.255.255/32",
    "::/128",
    "::1/128",
    "::ffff:0:0/96",
    "64:ff9b::/96",
    "64:ff9b:1::/48",
    "100::/64",
    "2001::/32",
    "2001:10::/28",
    "2001:20::/28",
    "2001:db8::/32",
    "2002::/16",
    "fc00::/7",
    "fe80::/10",
    "fec0::/10",
    "ff00::/8",
))


class UnsafeUrlError(ValueError):
    """The URL is not a public http(s) endpoint."""


def _normalized_ip(value: str) -> ipaddress._BaseAddress:
    ip = ipaddress.ip_address(value)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _blocked(ip: ipaddress._BaseAddress) -> bool:
    ip = _normalized_ip(str(ip))
    if not ip.is_global:
        return True
    return any(ip in network for network in _BLOCKED_NETWORKS)


def _resolve_public_target(
    url: str,
    *,
    allowed_networks: Iterable[ipaddress._BaseNetwork] = (),
) -> tuple:
    parsed = urlparse(str(url or ""))
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeUrlError("only public http(s) URLs are allowed")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("credentials in URLs are not allowed")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise UnsafeUrlError(f"invalid port: {exc}") from exc
    try:
        infos = socket.getaddrinfo(
            parsed.hostname, port, type=socket.SOCK_STREAM,
        )
    except OSError as exc:
        raise UnsafeUrlError(f"cannot resolve host: {exc}") from exc
    allowed = tuple(allowed_networks)
    candidates: list[tuple[tuple, ipaddress._BaseAddress]] = []
    for info in infos:
        try:
            ip = _normalized_ip(str(info[4][0]))
        except ValueError:
            continue
        if any(ip in network for network in allowed):
            candidates.append((info, ip))
            continue
        if _blocked(ip):
            raise UnsafeUrlError("private/non-public URL is not allowed")
        candidates.append((info, ip))
    if not candidates:
        raise UnsafeUrlError("host did not resolve to an allowed address")
    return parsed, candidates[0][1]


def validate_public_url(
    url: str,
    *,
    allowed_networks: Iterable[ipaddress._BaseNetwork] = (),
    resolve: bool = True,
) -> str:
    """Return ``url`` when it is an http(s) URL resolving only to public IPs."""
    if not resolve:
        parsed = urlparse(str(url or ""))
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise UnsafeUrlError("only public http(s) URLs are allowed")
        if parsed.username or parsed.password:
            raise UnsafeUrlError("credentials in URLs are not allowed")
        return url
    _resolve_public_target(url, allowed_networks=allowed_networks)
    return url


def resolve_public_target(
    url: str,
    *,
    allowed_networks: Iterable[ipaddress._BaseNetwork] = (),
) -> tuple[str, int, str]:
    """Resolve an allowed URL once and return ``(host, port, ip)``.

    Callers that use a non-urllib client (for example ``git``) can pin their
    connection to the returned address instead of resolving the hostname again.
    """
    parsed, ip = _resolve_public_target(url, allowed_networks=allowed_networks)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return str(parsed.hostname or ""), port, str(ip)


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, ip: str, *, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self._connect_ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._connect_ip, self.port),
            self.timeout,
            self.source_address,
        )


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, ip: str, *, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self._connect_ip = ip

    def connect(self) -> None:
        raw = socket.create_connection(
            (self._connect_ip, self.port),
            self.timeout,
            self.source_address,
        )
        # The peer is pinned to a validated IP, while SNI and certificate
        # verification continue to use the original hostname.
        self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


@contextmanager
def open_public_url(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 10.0,
    follow_redirects: bool = True,
    max_redirects: int = 5,
    allowed_networks: Iterable[ipaddress._BaseNetwork] = (),
):
    """Open an HTTP(S) request without re-resolving the hostname.

    Redirects are validated and re-pinned one hop at a time.  The yielded
    ``HTTPResponse`` is valid only inside the context manager.
    """
    current = str(url or "")
    method = method.upper()
    hops = max_redirects if follow_redirects else 0
    for _ in range(hops + 1):
        parsed, ip = _resolve_public_target(current, allowed_networks=allowed_networks)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        host = str(parsed.hostname or "")
        if parsed.scheme == "https":
            conn = _PinnedHTTPSConnection(host, port, str(ip), timeout=timeout)
        else:
            conn = _PinnedHTTPConnection(host, port, str(ip), timeout=timeout)
        target = parsed.path or "/"
        if parsed.query:
            target += "?" + parsed.query
        request_headers = {"Connection": "close"}
        request_headers.update(headers or {})
        try:
            conn.request(method, target, body=body, headers=request_headers)
            response = conn.getresponse()
        except Exception:
            conn.close()
            raise
        location = response.getheader("Location") if response.status in {
            301, 302, 303, 307, 308,
        } else None
        if follow_redirects and response.status in {301, 302, 303, 307, 308} and not location:
            response.close()
            conn.close()
            raise UnsafeUrlError("redirect without Location")
        if location is not None and follow_redirects:
            response.close()
            conn.close()
            if method not in {"GET", "HEAD"}:
                raise UnsafeUrlError("redirects are not followed for non-GET requests")
            current = urljoin(current, location)
            continue
        try:
            yield response
        finally:
            response.close()
            conn.close()
        return
    raise UnsafeUrlError("too many redirects")
