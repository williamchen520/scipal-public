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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.environ.get("SCIPAL_DESKTOP_URL", ""))
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--print-url", action="store_true")
    args = parser.parse_args(argv)
    if not args.url:
        parser.error("--url or SCIPAL_DESKTOP_URL is required")
    try:
        target = remote_target(args.url)
    except ValueError as exc:
        parser.error(str(exc))
    if args.print_url:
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
    webview.create_window(
        "SciPal Workbench", target, width=args.width, height=args.height,
    )
    webview.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
