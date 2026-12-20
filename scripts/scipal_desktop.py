#!/usr/bin/env python3
"""Minimal PyWebView desktop shell for the SciPal workbench (POC)."""
from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys
import threading
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def build_url(base_url: str, page: str, token: str) -> str:
    page = page if page.startswith("/") else "/" + page
    parsed = urllib.parse.urlsplit(base_url.rstrip("/") + page)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    query.append(("desktop_token", token))
    return urllib.parse.urlunsplit((
        parsed.scheme, parsed.netloc, parsed.path,
        urllib.parse.urlencode(query), parsed.fragment,
    ))


def _prepare_environment() -> str:
    token = secrets.token_urlsafe(32)
    os.environ["SCIPAL_DESKTOP_TOKEN"] = token
    os.environ.setdefault(
        "SCIPAL_DESKTOP_USER_ID", getpass.getuser() or "desktop",
    )
    os.environ.setdefault(
        "SCIPAL_DESKTOP_WORKSPACE_ID",
        os.environ.get("SCIPAL_DEFAULT_WORKSPACE_ID", "ws_default"),
    )
    os.environ.setdefault("SCIPAL_SECRET_KEY", secrets.token_urlsafe(48))
    return token


def _load_app():
    from api_server_factory import create_app

    return create_app()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", default="/package-workbench.html")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--print-url", action="store_true")
    args = parser.parse_args(argv)

    token = _prepare_environment()
    from werkzeug.serving import make_server

    app = _load_app()
    server = make_server("127.0.0.1", args.port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = build_url(f"http://127.0.0.1:{server.server_port}", args.page, token)
    print(f"SCIPAL_DESKTOP url={url}", flush=True)
    if args.print_url:
        server.shutdown()
        server.server_close()
        return 0
    try:
        try:
            import webview
        except ImportError:
            print(
                "pywebview is not installed; run: pip install -r requirements-desktop.txt",
                file=sys.stderr,
            )
            return 2
        webview.create_window(
            "SciPal Workbench", url, width=args.width, height=args.height,
        )
        webview.start()
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
