#!/usr/bin/env python3
"""Minimal PyWebView desktop shell for the SciPal workbench (POC)."""
from __future__ import annotations

import argparse
import os
import secrets
import sys
import threading
import time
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


def desktop_page(page: str, web: bool) -> str:
    return page or ("/" if web else "/package-workbench.html")


def resolve_surface(page: str, web: bool, legacy: bool, dist_available: bool) -> tuple[str, bool]:
    if web and legacy:
        raise ValueError("--web and --legacy are mutually exclusive")
    use_web = web or (not legacy and not page and dist_available)
    return desktop_page(page, use_web), use_web


def remote_target(url: str) -> str:
    parsed = urllib.parse.urlsplit(str(url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("remote URL must be http(s) with a host")
    return url


def desktop_identity(configured_user: str = "", configured_workspace: str = "") -> tuple[str, str]:
    default_workspace = (
        os.environ.get("SCIPAL_DEFAULT_WORKSPACE_ID", "").strip() or "ws_default"
    )
    if configured_user.strip():
        return (
            configured_user.strip(),
            configured_workspace.strip() or default_workspace,
        )
    try:
        from services.tenancy import bootstrap_default_workspace

        result = bootstrap_default_workspace() or {}
        return (
            str(result.get("owner_user_id") or "user_local"),
            str(result.get("workspace_id") or configured_workspace or default_workspace),
        )
    except Exception:
        return (
            "user_local",
            configured_workspace.strip() or default_workspace,
        )


def _prepare_environment() -> str:
    token = secrets.token_urlsafe(32)
    os.environ["SCIPAL_DESKTOP_TOKEN"] = token
    user_id, workspace_id = desktop_identity(
        os.environ.get("SCIPAL_DESKTOP_USER_ID", ""),
        os.environ.get("SCIPAL_DESKTOP_WORKSPACE_ID", ""),
    )
    os.environ["SCIPAL_DESKTOP_USER_ID"] = user_id
    os.environ["SCIPAL_DESKTOP_WORKSPACE_ID"] = workspace_id
    os.environ.setdefault("SCIPAL_SECRET_KEY", secrets.token_urlsafe(48))
    return token


def _load_app(web: bool = False):
    from api_server_factory import AppConfig, create_app

    if web:
        dist = ROOT / "web" / "dist"
        if not (dist / "index.html").is_file():
            raise FileNotFoundError("web/dist/index.html missing; run npm run build in web/")
        return create_app(AppConfig(static_folder=dist, spa_fallback=True))
    return create_app()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", default="")
    parser.add_argument("--web", action="store_true",
                        help="serve the built Vue SPA from web/dist")
    parser.add_argument("--legacy", action="store_true",
                        help="force the legacy frontend page")
    parser.add_argument("--url", default="",
                        help="load a remote SciPal URL without starting local Flask")
    parser.add_argument("--serve", action="store_true",
                        help="run the local backend without a window (sidecar mode)")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--print-url", action="store_true")
    args = parser.parse_args(argv)

    if args.url:
        if args.serve or args.web or args.legacy or args.page:
            parser.error("--url cannot be combined with --serve/--web/--legacy/--page")
        try:
            target = remote_target(args.url)
        except ValueError as exc:
            parser.error(str(exc))
        print(f"SCIPAL_DESKTOP remote={target}", flush=True)
        if args.print_url:
            return 0
        try:
            import webview
        except ImportError:
            print(
                "pywebview is not installed; run: pip install -r requirements-desktop.txt",
                file=sys.stderr,
            )
            return 2
        webview.create_window(
            "SciPal Workbench", target, width=args.width, height=args.height,
        )
        webview.start()
        return 0

    token = _prepare_environment()
    from werkzeug.serving import make_server

    dist_available = (ROOT / "web" / "dist" / "index.html").is_file()
    try:
        target_page, use_web = resolve_surface(
            args.page, args.web, args.legacy, dist_available,
        )
    except ValueError as exc:
        parser.error(str(exc))
    try:
        app = _load_app(web=use_web)
    except FileNotFoundError as exc:
        print(f"SCIPAL_DESKTOP {exc}", file=sys.stderr)
        return 2
    server = make_server("127.0.0.1", args.port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = build_url(
        f"http://127.0.0.1:{server.server_port}",
        target_page, token,
    )
    print(f"SCIPAL_DESKTOP url={url}", flush=True)
    if args.print_url:
        server.shutdown()
        server.server_close()
        return 0
    if args.serve:
        print("SCIPAL_DESKTOP_SERVING", flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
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
