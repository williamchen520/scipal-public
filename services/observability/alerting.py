"""Minimal webhook alerting for SciPal.

Design constraints:
- standard library only
- fire-and-forget; never fail the request path
- disabled when SCIPAL_ALERT_WEBHOOK_URL is unset
- deduplicate by (rule, target) for a configurable interval
- no request bodies, credentials, or raw IPs in the payload
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request
from collections import defaultdict, deque

from flask import request
from dataclasses import dataclass
from typing import Any, Callable

LOGGER = logging.getLogger(__name__)

Transport = Callable[[str, dict[str, Any], float], None]


@dataclass(frozen=True)
class Alert:
    rule: str
    target: str
    severity: str
    summary: str
    details: dict[str, Any]


class AuthFailureWindow:
    """Sliding-window counter for 401/403 probes, keyed by a hashed IP."""

    def __init__(self, threshold: int = 20, window_seconds: int = 60, clock: Callable[[], float] = time.monotonic):
        self.threshold = max(1, threshold)
        self.window_seconds = max(1, window_seconds)
        self.clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def hit(self, key: str) -> bool:
        now = self.clock()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        bucket.append(now)
        if len(bucket) >= self.threshold:
            bucket.clear()
            return True
        return False


def _post_json(url: str, payload: dict[str, Any], timeout: float) -> None:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "scipal-alert/1"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        response.read(1)


class WebhookAlerter:
    def __init__(
        self,
        url: str,
        *,
        min_interval_seconds: float = 300,
        timeout_seconds: float = 3,
        transport: Transport | None = None,
        background: bool = True,
        clock: Callable[[], float] = time.monotonic,
    ):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("alert webhook must be an http(s) URL")
        self.url = url
        self.min_interval_seconds = max(0, min_interval_seconds)
        self.timeout_seconds = max(0.1, timeout_seconds)
        self.transport = transport or _post_json
        self.background = background
        self.clock = clock
        self._last_sent: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()
        self._threads: list[threading.Thread] = []

    def emit(self, alert: Alert) -> bool:
        """Queue one alert. Returns False when deduplicated."""
        now = self.clock()
        key = (alert.rule, alert.target)
        with self._lock:
            last = self._last_sent.get(key)
            if last is not None and now - last < self.min_interval_seconds:
                return False
            self._last_sent[key] = now

        payload = {
            "source": "scipal",
            "rule": alert.rule,
            "target": alert.target,
            "severity": alert.severity,
            "summary": alert.summary,
            "details": alert.details,
            "ts": int(time.time()),
        }
        if self.background:
            thread = threading.Thread(target=self._send, args=(payload,), daemon=True, name="scipal-alert")
            with self._lock:
                self._threads = [item for item in self._threads if item.is_alive()]
                self._threads.append(thread)
            thread.start()
        else:
            self._send(payload)
        return True

    def _send(self, payload: dict[str, Any]) -> None:
        try:
            self.transport(self.url, payload, self.timeout_seconds)
        except Exception as exc:  # alerting must not break the request
            LOGGER.warning("alert webhook failed: %s", exc)


def _hashed_ip(remote_addr: str | None) -> str:
    value = (remote_addr or "unknown").encode("utf-8", "replace")
    return hashlib.sha256(value).hexdigest()[:12]


def register_alerting(app, alerter: WebhookAlerter | None = None) -> WebhookAlerter | None:
    """Attach a minimal 5xx + auth-probe alerter to a Flask app.

    Disabled when no webhook URL is configured. Callers may inject an alerter
    in tests; the default reads environment variables.
    """
    if alerter is None:
        url = os.environ.get("SCIPAL_ALERT_WEBHOOK_URL", "").strip()
        if not url:
            return None
        alerter = WebhookAlerter(
            url,
            min_interval_seconds=float(os.environ.get("SCIPAL_ALERT_MIN_INTERVAL_SECONDS", "300")),
            timeout_seconds=float(os.environ.get("SCIPAL_ALERT_TIMEOUT_SECONDS", "3")),
        )

    auth_window = AuthFailureWindow(
        threshold=int(os.environ.get("SCIPAL_ALERT_AUTH_THRESHOLD", "20")),
        window_seconds=int(os.environ.get("SCIPAL_ALERT_AUTH_WINDOW_SECONDS", "60")),
    )
    app.extensions["scipal_alerting"] = alerter

    @app.after_request
    def _emit_response_alerts(response):
        path = request.path
        if response.status_code >= 500:
            alerter.emit(
                Alert(
                    rule="http_5xx",
                    target=path,
                    severity="page",
                    summary="unhandled 5xx response",
                    details={"status": response.status_code, "method": request.method, "path": path},
                )
            )
        elif response.status_code in (401, 403):
            ip_key = _hashed_ip(request.remote_addr)
            if auth_window.hit(ip_key):
                alerter.emit(
                    Alert(
                        rule="auth_probe",
                        target=f"ip:{ip_key}",
                        severity="page",
                        summary="401/403 rate threshold exceeded",
                        details={"status": response.status_code, "path": path, "window_seconds": auth_window.window_seconds},
                    )
                )
        return response

    return alerter
