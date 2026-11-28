from __future__ import annotations

import unittest
from unittest.mock import patch

from flask import Flask

from services.observability.alerting import Alert, AuthFailureWindow, WebhookAlerter, register_alerting


class FakeTransport:
    def __init__(self):
        self.calls = []

    def __call__(self, url, payload, timeout):
        self.calls.append((url, payload, timeout))


class AlertingTests(unittest.TestCase):
    def test_emit_deduplicates_same_rule_target(self):
        clock = [100.0]
        sent = FakeTransport()
        alerter = WebhookAlerter(
            "https://alerts.example/hook",
            min_interval_seconds=300,
            transport=sent,
            background=False,
            clock=lambda: clock[0],
        )
        event = Alert("http_5xx", "/api/boom", "page", "boom", {"status": 500})
        self.assertTrue(alerter.emit(event))
        self.assertFalse(alerter.emit(event))
        clock[0] += 301
        self.assertTrue(alerter.emit(event))
        self.assertEqual(len(sent.calls), 2)
        self.assertEqual(sent.calls[0][1]["rule"], "http_5xx")

    def test_transport_failure_is_swallowed(self):
        def broken(url, payload, timeout):
            raise OSError("no route")

        alerter = WebhookAlerter(
            "https://alerts.example/hook",
            transport=broken,
            background=False,
        )
        self.assertTrue(alerter.emit(Alert("http_5xx", "/api/x", "page", "x", {})))

    def test_invalid_url_rejected(self):
        with self.assertRaises(ValueError):
            WebhookAlerter("file:///tmp/alert")

    def test_auth_window(self):
        clock = [0.0]
        window = AuthFailureWindow(threshold=2, window_seconds=60, clock=lambda: clock[0])
        self.assertFalse(window.hit("ip-a"))
        self.assertTrue(window.hit("ip-a"))
        clock[0] = 61
        self.assertFalse(window.hit("ip-a"))

    def test_flask_5xx_and_auth_alerts(self):
        sent = FakeTransport()
        alerter = WebhookAlerter(
            "https://alerts.example/hook",
            transport=sent,
            background=False,
        )
        app = Flask(__name__)
        app.testing = False

        @app.route("/boom")
        def boom():
            raise RuntimeError("boom")

        @app.route("/unauthorized")
        def unauthorized():
            return {"error": "no"}, 401

        with patch.dict("os.environ", {"SCIPAL_ALERT_AUTH_THRESHOLD": "2"}):
            register_alerting(app, alerter)
            client = app.test_client()
            self.assertEqual(client.get("/boom").status_code, 500)
            self.assertEqual(client.get("/unauthorized").status_code, 401)
            self.assertEqual(client.get("/unauthorized").status_code, 401)

        rules = [call[1]["rule"] for call in sent.calls]
        self.assertIn("http_5xx", rules)
        self.assertIn("auth_probe", rules)


if __name__ == "__main__":
    unittest.main()
