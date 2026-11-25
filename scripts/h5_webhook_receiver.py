#!/usr/bin/env python3
"""Reference H5 digest webhook receiver: verify, time-window, dedupe."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--secret", default=os.environ.get("SCIPAL_H5_DIGEST_WEBHOOK_SECRET", ""))
    parser.add_argument("--window", type=int, default=300)
    parser.add_argument("--log", default="logs/h5_webhook_received.jsonl")
    args = parser.parse_args()
    if not args.secret:
        raise SystemExit("SCIPAL_H5_DIGEST_WEBHOOK_SECRET or --secret is required")
    log_path = Path(args.log)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("content-length", "0")))
            timestamp = self.headers.get("X-SciPal-Timestamp", "")
            signature = self.headers.get("X-SciPal-Signature", "")
            delivery_id = self.headers.get("X-SciPal-Delivery-Id", "")
            if not timestamp or not signature or not delivery_id:
                self.send_response(400); self.end_headers(); return
            try:
                age = abs(time.time() - int(timestamp))
            except ValueError:
                self.send_response(400); self.end_headers(); return
            if age > args.window:
                self.send_response(400); self.end_headers(); return
            expected = "sha256=" + hmac.new(
                args.secret.encode(), timestamp.encode() + b"." + raw, hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(signature, expected):
                self.send_response(401); self.end_headers(); return
            if delivery_id in seen:
                self.send_response(204); self.end_headers(); return
            data = json.loads(raw.decode("utf-8"))
            seen.add(delivery_id)
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({
                    "delivery_id": delivery_id, "received_at": time.time(),
                    "counts": data.get("counts", {}),
                }, ensure_ascii=False) + "\n")
            self.send_response(204); self.end_headers()

        def log_message(self, *args):
            pass

    print(f"h5 webhook receiver on {args.host}:{args.port}")
    HTTPServer((args.host, args.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
