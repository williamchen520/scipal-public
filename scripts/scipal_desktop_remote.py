#!/usr/bin/env python3
"""Thin PyWebView client for a remote SciPal deployment (no local backend)."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.desktop_common import remote_target
from scripts.desktop_config import APP_VERSION, config_path, load_config, save_url

SETUP_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Connect SciPal</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0b1020; color: #e2e8f0; padding: 48px; }
    main { max-width: 560px; margin: 0 auto; background: #131c31; border: 1px solid #1e3a5f; border-radius: 12px; padding: 24px; }
    h1 { margin-top: 0; color: #f5c542; }
    p { color: #94a3b8; line-height: 1.6; }
    input { width: 100%; box-sizing: border-box; padding: 10px; border-radius: 6px; border: 1px solid #1e3a5f; background: #0f1a2e; color: #e2e8f0; }
    button { margin-top: 14px; padding: 10px 18px; border: 0; border-radius: 6px; background: #1a5fb4; color: white; cursor: pointer; }
    .error { color: #f87171; min-height: 20px; }
  </style>
</head>
<body>
<main>
  <h1>Connect SciPal</h1>
  <p>Enter the URL of an existing SciPal deployment. The URL is stored locally.</p>
  <input id="url" type="url" placeholder="https://scipal.example" autofocus>
  <div><button onclick="connect()">Connect</button></div>
  <p id="error" class="error"></p>
</main>
<script>
async function connect() {
  const value = document.getElementById('url').value.trim();
  const error = document.getElementById('error');
  if (!value) { error.textContent = 'URL is required'; return; }
  const result = await window.pywebview.api.save(value);
  if (!result.ok) { error.textContent = result.error; return; }
  error.textContent = '';
  window.location.href = result.url;
}
</script>
</body>
</html>"""


class SetupBridge:
    def __init__(self, config_file: Path):
        self.config_file = config_file

    def save(self, url: str) -> dict:
        try:
            target = remote_target(url)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        save_url(target, self.config_file)
        return {"ok": True, "url": target}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.environ.get("SCIPAL_DESKTOP_URL", ""))
    parser.add_argument("--config", default="")
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--print-url", action="store_true")
    parser.add_argument(
        "--version", action="version", version=f"SciPalRemote {APP_VERSION}",
    )
    args = parser.parse_args(argv)
    if args.url and args.setup:
        parser.error("--url and --setup cannot be combined")
    config_file = Path(args.config) if args.config else config_path()

    target = ""
    if args.url:
        try:
            target = remote_target(args.url)
        except ValueError as exc:
            parser.error(str(exc))
    elif not args.setup:
        target = str(load_config(config_file).get("url") or "")
        if target:
            try:
                target = remote_target(target)
            except ValueError:
                target = ""
    if not target and args.print_url:
        print("no SciPal URL configured; use --url or first-run setup", file=sys.stderr)
        return 2
    if target and args.print_url:
        print(f"SCIPAL_DESKTOP remote={target}", flush=True)
        return 0

    try:
        import webview
    except ImportError:
        print(
            "pywebview is not installed; run: pip install -r requirements-desktop.txt",
            file=sys.stderr,
        )
        return 2
    if not target:
        webview.create_window(
            "Connect SciPal", html=SETUP_HTML,
            js_api=SetupBridge(config_file),
            width=620, height=380,
        )
    else:
        webview.create_window(
            "SciPal Workbench", target, width=args.width, height=args.height,
        )
    webview.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
