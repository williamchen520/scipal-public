"""ETH-01: PDF access policy for restricted licenses."""

from __future__ import annotations

import os

RESTRICTED_MARKERS = ("nc", "nd", "all-rights-reserved")


def is_restricted(license_value: str) -> bool:
    value = (license_value or "").lower().replace("_", "-").replace(" ", "-")
    return any(marker in value for marker in RESTRICTED_MARKERS)


def allow_restricted_pdf(license_value: str) -> bool:
    """Restricted PDFs need an explicit operator opt-in for same-workspace use."""
    if not is_restricted(license_value):
        return True
    return os.environ.get("SCIPAL_PDF_ALLOW_RESTRICTED", "0") == "1"


def can_read_pdf(license_value: str, uploaded_by: str, user_id: str) -> bool:
    """Restricted PDFs are owner-scoped; legacy rows without uploaded_by stay workspace-scoped."""
    if not is_restricted(license_value):
        return True
    if not uploaded_by:
        return True
    return bool(user_id) and str(user_id) == str(uploaded_by)


def can_delete_paper(uploaded_by: str, user_id: str) -> bool:
    """Only the uploader may delete; legacy rows without an owner stay workspace-scoped."""
    if not uploaded_by:
        return True
    return bool(user_id) and str(user_id) == str(uploaded_by)
