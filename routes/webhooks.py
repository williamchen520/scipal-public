"""Signed inbound webhooks (HMAC-authenticated, no session)."""
from __future__ import annotations

import json
import os

from flask import Blueprint, jsonify, request

from services.db.h5_webhook_store import store_delivery
from services.h5_webhook import verify

MAX_PAYLOAD_BYTES = 256 * 1024


def _secret() -> str:
    return (
        os.environ.get("SCIPAL_H5_WEBHOOK_SECRET", "").strip()
        or os.environ.get("SCIPAL_H5_DIGEST_WEBHOOK_SECRET", "").strip()
    )


def read_bounded_payload() -> bytes | None:
    """Read at most MAX_PAYLOAD_BYTES; return None when the body is larger."""
    length = request.content_length
    if length is not None and length > MAX_PAYLOAD_BYTES:
        return None
    raw = request.stream.read(MAX_PAYLOAD_BYTES + 1)
    return raw if len(raw) <= MAX_PAYLOAD_BYTES else None


def build_webhooks_blueprint() -> Blueprint:
    bp = Blueprint("webhooks", __name__)

    @bp.post("/api/webhooks/h5-digest")
    def h5_digest():
        secret = _secret()
        if not secret:
            return jsonify({"error": "webhook secret is not configured"}), 503
        raw = read_bounded_payload()
        if raw is None:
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
            store_delivery(
                delivery_id=delivery_id,
                generated_at=generated_at,
                counts=counts,
                payload=payload,
            )
        except Exception:
            return jsonify({"error": "delivery store unavailable"}), 503
        # Duplicate delivery ids are idempotent successes.
        return "", 204

    return bp
