"""Desktop client connection settings (non-secret URL only)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from scripts.desktop_common import remote_target

APP_NAME = "SciPal"
APP_VERSION = "0.1.0"
CONFIG_FILE = "desktop.json"


def config_path() -> Path:
    override = os.environ.get("SCIPAL_DESKTOP_CONFIG_DIR", "").strip()
    if override:
        return Path(override) / CONFIG_FILE
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_NAME / CONFIG_FILE


def load_config(path: Path | None = None) -> dict:
    target = path or config_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_url(url: str, path: Path | None = None) -> Path:
    target = remote_target(url)
    config_file = path or config_path()
    data = load_config(config_file)
    data["url"] = target
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    return config_file
