"""ETH-05: decide whether retrieved text may leave for a cloud LLM."""

from __future__ import annotations

import os
import ipaddress
import socket
from urllib.parse import urlparse

CLOUD_PROVIDERS = {"openai", "deepseek", "anthropic", "dashscope", "azure"}
BLOCKED_LICENSES = {"nc", "nd", "unknown", "user-upload", "all-rights-reserved"}


def _hostname(host: str) -> str:
    raw = (host or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else "//" + raw)
    return (parsed.hostname or "").strip().lower()


def _resolved_ips(name: str) -> list:
    try:
        return [ipaddress.ip_address(name)]
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(name, None)
    except OSError:
        return []
    addresses = []
    for info in infos:
        try:
            addresses.append(ipaddress.ip_address(info[4][0]))
        except ValueError:
            continue
    return addresses


def is_cloud(provider: str, host: str = "") -> bool:
    """Classify by the actual target host, falling back to the provider name.

    A provider labelled ``ollama`` can point at a public host, and an
    ``openai`` provider can point at a loopback/private gateway. Literal IPs
    and resolvable hostnames therefore win over the provider label. If the
    host cannot be resolved, keep the historical provider-based decision.
    """
    name = _hostname(host)
    if name == "localhost" or name.endswith(".localhost"):
        return False
    addresses = _resolved_ips(name) if name else []
    if addresses:
        return any(address.is_global for address in addresses)
    return (provider or "").lower() in CLOUD_PROVIDERS


def _normalize(license_value: str) -> str:
    return (license_value or "").strip().lower().replace("_", "-").replace(" ", "-")


def may_export(license_value: str, source: str = "", confirmed: bool = False) -> bool:
    """NC / ND / unknown / user-upload text needs explicit confirmation."""
    if confirmed:
        return True
    if _normalize(source) in {"user-upload", "upload"}:
        return False
    value = _normalize(license_value)
    if not value:
        return False
    return not any(blocked in value for blocked in BLOCKED_LICENSES)


def require_exportable(license_value: str, source: str = "", confirmed: bool = False) -> None:
    if not may_export(license_value, source=source, confirmed=confirmed):
        raise PermissionError(
            "cloud LLM export blocked: license/source requires explicit confirmation"
        )


def confirmation_from_env() -> bool:
    return os.environ.get("SCIPAL_CLOUD_EXPORT_CONFIRMED", "0") == "1"


def filter_env_for_cloud(env: dict, provider: str, host: str = "") -> dict:
    """Drop explicitly restricted passages before building a cloud envelope.

    Empty/missing license is treated as legacy-unlabelled and left in place so
    existing local corpora are not silently emptied. Explicit NC/ND/unknown and
    user-upload items are removed.
    """
    if not is_cloud(provider, host):
        return env
    by_paper = {
        str(item.get("paper_id") or ""): str(item.get("license") or "")
        for item in env.get("paragraphs") or []
    }
    for key in ("paragraphs", "parent_contexts"):
        kept = []
        for item in env.get(key) or []:
            license_value = str(item.get("license") or by_paper.get(str(item.get("paper_id") or ""), ""))
            source = str(item.get("source") or "")
            if license_value and not may_export(license_value, source=source):
                continue
            kept.append(item)
        env[key] = kept
    return env
