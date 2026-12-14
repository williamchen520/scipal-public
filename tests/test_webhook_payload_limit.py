"""DOS-04: webhook body is bounded before it is read into memory."""

from __future__ import annotations

import os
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


if __name__ == "__main__":
    unittest.main()
