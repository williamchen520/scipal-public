"""P4b2b1 tenant-pilot search path switch."""

from __future__ import annotations

import os

TABLES = {"reviews", "notes", "projects", "experiments", "claims", "publication", "arbitration", "tasks", "watch", "systematic", "references", "protocols"}


def enabled_tables() -> set[str]:
    raw = os.environ.get("SCIPAL_TENANT_PILOT", "")
    return {part.strip().lower() for part in raw.split(",") if part.strip()} & TABLES


def set_search_path(pg, table: str) -> None:
    """Route one service to its tenant copy when the pilot is enabled."""
    if table == "claims":
        pg.execute("SET search_path TO claims, lib_ws_default, public")
    elif table == "publication":
        pg.execute("SET search_path TO publication, lib_ws_default, public")
    elif table == "arbitration":
        pg.execute("SET search_path TO arbitration, public")
    elif table in enabled_tables():
        pg.execute("SET search_path TO lib_ws_default, public")
    else:
        pg.execute("SET search_path TO public")
