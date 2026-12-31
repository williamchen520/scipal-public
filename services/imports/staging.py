"""Tenant-scoped import staging paths without upload/session dependencies."""

from __future__ import annotations

import os
from pathlib import Path


def tenant_staging_root(tenant_id: str) -> Path:
    """Return the staging directory for an already validated tenant id."""
    tenant = str(tenant_id or "").strip().lower()
    raw = os.environ.get("SCIPAL_IMPORT_STAGING_ROOT", "").strip()
    if raw:
        return (Path(raw).expanduser().resolve() / tenant)
    return (
        Path(__file__).resolve().parents[2]
        / "data"
        / "tenants"
        / tenant
        / "imports"
        / "staging"
    ).resolve()
