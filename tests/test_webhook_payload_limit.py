"""DOS-04: webhook body is bounded before it is read into memory."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import unittest
from unittest import mock

from flask import Flask

from routes.webhooks import MAX_PAYLOAD_BYTES, build_webhooks_blueprint, read_bounded_payload


class WebhookPayloadLimitTests(unittest.TestCase):
    def test_helper_rejects_oversize_stream(self) -> None:
        app = Flask(__name__)
        with app.test_request_context(
            "/api/webhooks/h5-digest", method="POST", data=b"x" * (MAX_PAYLOAD_BYTES + 1)
        ):
            self.assertIsNone(read_bounded_payload())

    def test_route_rejects_oversize_body_with_413(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(build_webhooks_blueprint())
        with mock.patch.dict(os.environ, {"SCIPAL_H5_WEBHOOK_SECRET": "s3cret"}):
            response = app.test_client().post(
                "/api/webhooks/h5-digest", data=b"x" * (MAX_PAYLOAD_BYTES + 1)
            )
        self.assertEqual(response.status_code, 413)

    def _client(self):
        app = Flask(__name__)
        app.register_blueprint(build_webhooks_blueprint())
        return app.test_client()

    def _headers(self, body: bytes, secret: str = "s3cret", delivery_id: str = "d1"):
        timestamp = str(int(time.time()))
        signature = "sha256=" + hmac.new(
            secret.encode("utf-8"),
            timestamp.encode("ascii") + b"." + body,
            hashlib.sha256,
        ).hexdigest()
        return {
            "X-SciPal-Timestamp": timestamp,
            "X-SciPal-Signature": signature,
            "X-SciPal-Delivery-Id": delivery_id,
        }

    def test_secret_missing_returns_503(self) -> None:
        client = self._client()
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_H5_WEBHOOK_SECRET": "", "SCIPAL_H5_DIGEST_WEBHOOK_SECRET": ""},
        ):
            response = client.post(
                "/api/webhooks/h5-digest", data=b"{}", headers=self._headers(b"{}")
            )
        self.assertEqual(response.status_code, 503)

    def test_signature_delivery_and_payload_validation(self) -> None:
        client = self._client()
        body = json.dumps({"counts": {"x": 1}, "generated_at": "now"}).encode()
        with mock.patch.dict(os.environ, {"SCIPAL_H5_WEBHOOK_SECRET": "s3cret"}):
            bad_sig = client.post(
                "/api/webhooks/h5-digest",
                data=body,
                headers=self._headers(body, secret="wrong"),
            )
            self.assertEqual(bad_sig.status_code, 401)
            missing_id = client.post(
                "/api/webhooks/h5-digest",
                data=body,
                headers=self._headers(body, delivery_id=""),
            )
            self.assertEqual(missing_id.status_code, 400)
            invalid_json = b"not-json"
            bad_json = client.post(
                "/api/webhooks/h5-digest",
                data=invalid_json,
                headers=self._headers(invalid_json),
            )
            self.assertEqual(bad_json.status_code, 400)
            bad_counts_body = json.dumps({"counts": []}).encode()
            bad_counts = client.post(
                "/api/webhooks/h5-digest",
                data=bad_counts_body,
                headers=self._headers(bad_counts_body),
            )
            self.assertEqual(bad_counts.status_code, 400)

    def test_success_returns_204_and_store_failure_returns_503(self) -> None:
        client = self._client()
        body = json.dumps({"counts": {"x": 1}, "generated_at": "now"}).encode()
        with mock.patch.dict(os.environ, {"SCIPAL_H5_WEBHOOK_SECRET": "s3cret"}), \
             mock.patch("routes.webhooks.store_delivery") as store:
            response = client.post(
                "/api/webhooks/h5-digest", data=body, headers=self._headers(body)
            )
        self.assertEqual(response.status_code, 204)
        store.assert_called_once()
        with mock.patch.dict(os.environ, {"SCIPAL_H5_WEBHOOK_SECRET": "s3cret"}), \
             mock.patch(
                 "routes.webhooks.store_delivery", side_effect=RuntimeError("boom")
             ):
            failed = client.post(
                "/api/webhooks/h5-digest", data=body, headers=self._headers(body)
            )
        self.assertEqual(failed.status_code, 503)


if __name__ == "__main__":
    unittest.main()
