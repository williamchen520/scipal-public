#!/usr/bin/env python3
"""Check a desktop release manifest against the current client version."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def _version(value: str) -> tuple[int, ...]:
    parts = []
    for item in str(value or "").strip().split("."):
        digits = "".join(char for char in item if char.isdigit())
        if not digits:
            raise ValueError(f"invalid version: {value!r}")
        parts.append(int(digits))
    if not parts:
        raise ValueError("version is required")
    return tuple(parts)


def evaluate_update(
    current_version: str,
    manifest: dict[str, Any],
    *,
    channel: str = "stable",
    allow_unsigned: bool = False,
) -> dict[str, Any]:
    target = str(manifest.get("version") or "")
    if not target:
        raise ValueError("manifest version is required")
    if str(manifest.get("channel") or "stable") != channel:
        return {
            "current": current_version,
            "target": target,
            "update_available": False,
            "allowed": False,
            "reason": "channel_mismatch",
        }
    available = _version(target) > _version(current_version)
    if not available:
        return {
            "current": current_version,
            "target": target,
            "update_available": False,
            "allowed": False,
            "reason": "not_newer",
        }
    signed = bool(manifest.get("signed"))
    allowed = signed or allow_unsigned
    return {
        "current": current_version,
        "target": target,
        "update_available": True,
        "allowed": allowed,
        "reason": "allowed" if allowed else "target_not_signed",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-version", default="")
    parser.add_argument("--manifest", default=str(ROOT / "dist-desktop" / "release.json"))
    parser.add_argument("--channel", default="stable")
    parser.add_argument("--allow-unsigned", action="store_true")
    args = parser.parse_args(argv)
    if not args.current_version:
        from scripts.desktop_config import APP_VERSION

        current = APP_VERSION
    else:
        current = args.current_version
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    result = evaluate_update(
        current, manifest, channel=args.channel,
        allow_unsigned=args.allow_unsigned,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
