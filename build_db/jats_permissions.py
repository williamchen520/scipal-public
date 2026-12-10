"""ETH-02: extract JATS <permissions> into structured license metadata."""

from __future__ import annotations

from typing import Any
from xml.etree import ElementTree as ET

XLINK = "{http://www.w3.org/1999/xlink}href"


def _text(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    return " ".join("".join(elem.itertext()).split())


def extract_permissions(front: ET.Element | None) -> dict[str, Any]:
    """Return license fields from a JATS <front> element.

    ``license`` is the SPDX-ish short name when the license-type is a known
    Creative Commons code; otherwise the raw license-type. ``license_url`` is
    the xlink:href. No license means an explicit empty result, not a guessed
    default.
    """
    empty = {
        "license": "",
        "license_url": "",
        "license_source": "",
        "copyright_statement": "",
        "copyright_holder": "",
    }
    if front is None:
        return empty
    permissions = front.find(".//permissions")
    if permissions is None:
        return empty
    license_elem = permissions.find(".//license")
    raw_type = ""
    url = ""
    if license_elem is not None:
        raw_type = (license_elem.get("license-type") or "").strip()
        url = (license_elem.get(XLINK) or license_elem.get("href") or "").strip()
        if not raw_type:
            raw_type = _text(license_elem)
    return {
        "license": raw_type,
        "license_url": url,
        "license_source": "jats-permissions" if (raw_type or url) else "",
        "copyright_statement": _text(permissions.find(".//copyright-statement")),
        "copyright_holder": _text(permissions.find(".//copyright-holder")),
    }
