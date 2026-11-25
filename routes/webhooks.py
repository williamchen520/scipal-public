"""Signed inbound webhooks (HMAC-authenticated, no session)."""
from __future__ import annotations

import json
import os

from flask import Blueprint, jsonify, request

from services.db.pg_pool import core_connection
from services.h5_webhook import verify

MAX_PAYLOAD_BYTES = 256 * 1024


def _secret() -> str:
    return (
        os.environ.get("SCIPAL_H5_WEBHOOK_SECRET", "").strip()
        or os.environ.get("SCIPAL_H5_DIGEST_WEBHOOK_SECRET", "").strip()
    )


def build_webhooks_blueprint() -> Blueprint:
    bp = Blueprint("webhooks", __name__)

    @bp.post("/api/webhooks/h5-digest")
    def h5_digest():
        secret = _secret()
        if not secret:
            return jsonify({"error": "webhook secret is not configured"}), 503
        raw = request.get_data(cache=True)
        if len(raw) > MAX_PAYLOAD_BYTES:
            return jsonify({"error": "payload too large"}), 413
        ok, reason = verify(
            raw,
            request.headers.get("X-SciPal-Timestamp", ""),
            request.headers.get("X-SciPal-Signature", ""),
            secret,
        )
        if not ok:
            return jsonify({"error": reason}), 401
        delivery_id = request.headers.get("X-SciPal-Delivery-Id", "").strip()
        if not delivery_id or len(delivery_id) > 128:
            return jsonify({"error": "delivery id is required"}), 400
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return jsonify({"error": "invalid json"}), 400
        counts = payload.get("counts") if isinstance(payload, dict) else None
        if not isinstance(counts, dict):
            return jsonify({"error": "counts must be an object"}), 400
        generated_at = payload.get("generated_at") if isinstance(payload, dict) else None
        try:
            with core_connection() as pg:
                row = pg.execute(
                    "INSERT INTO public.h5_webhook_delivery "
                    "(delivery_id, generated_at, counts, payload, signature_verified) "
                    "VALUES (%s, %s, %s, %s, true) "
                    "ON CONFLICT (delivery_id) DO NOTHING RETURNING delivery_id",
                    (delivery_id, generated_at, json.dumps(counts), json.dumps(payload)),
                ).fetchone()
                pg.commit()
        except Exception:
            return jsonify({"error": "delivery store unavailable"}), 503
        # Duplicate delivery ids are idempotent successes.
        return ("", 204) if not row else ("", 204)

    return bp
