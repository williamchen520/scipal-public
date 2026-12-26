"""ETH-08: PMC OA package lookup and Unpaywall license whitelist."""

from __future__ import annotations

import re
from typing import Any
from xml.etree import ElementTree as ET

OA_FCGI = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"
LINK = re.compile(r'href="([^"]+)"')
ALLOWED_LICENSES = {"cc by", "cc-by", "cc0", "cc-0", "apache-2.0", "apache 2.0"}


def parse_oa_links(xml_text: str) -> list[str]:
    """Return package links from an OA service response."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return LINK.findall(xml_text)
    return [
        elem.get("href", "")
        for elem in root.iter()
        if elem.tag.lower().endswith("link") and elem.get("href")
    ]


def commercial_use_allowed(license_value: str) -> bool:
    value = (license_value or "").strip().lower().replace("_", "-")
    if "nc" in value or "nd" in value:
        return False
    if value.startswith(("cc by", "cc-by", "cc0", "cc-0")):
        return True
    return value.startswith(("apache-2.0", "apache 2.0"))


def unpaywall_allowed(record: dict[str, Any]) -> bool:
    if not record.get("is_oa"):
        return False
    location = record.get("best_oa_location") or {}
    return commercial_use_allowed(str(location.get("license") or ""))
