"""Serve built web + real Flask API for Playwright integration tests."""

from __future__ import annotations

import http.client
import mimetypes
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def load_llm_env() -> None:
    path = ROOT / ".env.llm.local"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.startswith("SCIPAL_LLM_") and value:
            os.environ[key] = value
DIST = ROOT / "web" / "dist"
WEB_PORT = int(os.environ.get("SCIPAL_E2E_WEB_PORT", "4176"))
API_PORT = int(os.environ.get("SCIPAL_E2E_API_PORT", "5001"))


def build_app():
    from api_server_factory import AppConfig, create_app

    return create_app(AppConfig(strict_env=False))


def session_cookie(app) -> str:
    from flask.sessions import SecureCookieSessionInterface

    serializer = SecureCookieSessionInterface().get_signing_serializer(app)
    data = {
        "user_id": os.environ.get("SCIPAL_E2E_USER_ID", "local"),
        "workspace_id": os.environ.get("SCIPAL_E2E_WORKSPACE_ID", "ws_default"),
    }
    return serializer.dumps(data)


class Handler(BaseHTTPRequestHandler):
    cookie = ""

    def log_message(self, *args):  # noqa: ANN002 - quiet test server
        pass

    def _proxy(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower() not in {"host", "connection", "content-length"}
        }
        conn = http.client.HTTPConnection("127.0.0.1", API_PORT, timeout=120)
        conn.request(self.command, self.path, body=body, headers=headers)
        response = conn.getresponse()
        payload = response.read()
        self.send_response(response.status)
        for key, value in response.getheaders():
            if key.lower() not in {"transfer-encoding", "connection", "content-length"}:
                self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionAbortedError):
            pass
        finally:
            conn.close()

    def _send_file(self, path: Path) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(str(path))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/api/"):
            return self._proxy()
        if self.path.startswith("/assets/"):
            target = (DIST / self.path.lstrip("/")).resolve()
            if target.is_file() and str(target).startswith(str(DIST.resolve())):
                return self._send_file(target)
        index = DIST / "index.html"
        body = index.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Set-Cookie", f"session={self.cookie}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        return self._proxy()


def main() -> None:
    load_llm_env()
    app = build_app()
    cookie = session_cookie(app)
    Handler.cookie = cookie
    server = make_server("127.0.0.1", API_PORT, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"real backend: http://127.0.0.1:{WEB_PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", WEB_PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
