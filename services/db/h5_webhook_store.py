"""Persistence adapter for signed H5 webhook deliveries."""

from __future__ import annotations

import json
from typing import Any

from services.db.pg_pool import core_connection


def store_delivery(*, delivery_id: str, generated_at: Any, counts: dict, payload: dict) -> None:
    """Insert once; duplicate delivery ids are idempotent successes."""
    with core_connection() as pg:
        pg.execute(
            "INSERT INTO public.h5_webhook_delivery "
            "(delivery_id, generated_at, counts, payload, signature_verified) "
            "VALUES (%s, %s, %s, %s, true) "
            "ON CONFLICT (delivery_id) DO NOTHING",
            (delivery_id, generated_at, json.dumps(counts), json.dumps(payload)),
        )
