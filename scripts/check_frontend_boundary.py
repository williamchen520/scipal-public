"""Frontend boundary guard: keep the Vue app and legacy pages separated."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
FRONTEND = ROOT / "frontend"
ARCH = ROOT / "ARCHITECTURE.json"
DESKTOP_SHELL = ROOT / "scripts" / "scipal_desktop.py"
API_FACTORY = ROOT / "api_server_factory.py"
API_FETCH = re.compile(r"""fetch\(\s*["']/api/""")


def main() -> int:
    errors: list[str] = []
    if not WEB.is_dir():
        errors.append("missing primary web/ frontend")
    if not (WEB / "src" / "api" / "client.ts").is_file():
        errors.append("missing web/src/api/client.ts")
    if not FRONTEND.is_dir():
        errors.append("missing legacy frontend/ directory")
    try:
        architecture = json.loads(ARCH.read_text(encoding="utf-8"))
        frontend = architecture.get("architecture", {}).get("frontend", {})
        surfaces = {
            item.get("id"): item for item in (frontend.get("surfaces") or [])
            if isinstance(item, dict)
        }
        for expected in ("web_vue", "legacy_pages", "desktop_shell"):
            if expected not in surfaces:
                errors.append(f"ARCHITECTURE.json missing frontend surface: {expected}")
        for surface in surfaces.values():
            raw = surface.get("path")
            if raw and not (ROOT / str(raw)).exists():
                errors.append(f"frontend surface path missing: {raw}")
        if "web/src/api/client.ts" not in str(
            (surfaces.get("web_vue") or {}).get("api_boundary") or ""
        ):
            errors.append("web_vue surface must declare web/src/api/client.ts")
    except (OSError, ValueError) as exc:
        errors.append(f"frontend architecture invalid: {exc}")
    if not DESKTOP_SHELL.is_file():
        errors.append("missing scripts/scipal_desktop.py")
    elif "SCIPAL_DESKTOP_TOKEN" not in DESKTOP_SHELL.read_text(encoding="utf-8"):
        errors.append("desktop shell does not use the local desktop token")
    if API_FACTORY.is_file() and "SCIPAL_DESKTOP_TOKEN" not in API_FACTORY.read_text(encoding="utf-8"):
        errors.append("desktop token auth hook missing from api_server_factory")
    if WEB.exists():
        for path in WEB.rglob("*.vue"):
            if "node_modules" in path.parts or "dist" in path.parts:
                continue
            if "src" not in path.parts:
                errors.append(f"Vue SFC outside web/src: {path.relative_to(ROOT)}")
        api_dir = WEB / "src" / "api"
        for path in (WEB / "src").rglob("*"):
            if path.suffix not in {".ts", ".js", ".vue"}:
                continue
            if api_dir in path.parents:
                continue
            if API_FETCH.search(path.read_text(encoding="utf-8", errors="ignore")):
                errors.append(
                    f"direct /api fetch outside web/src/api: {path.relative_to(ROOT)}"
                )
    for path in FRONTEND.rglob("*.vue"):
        if path.name != "viewer-vue.html":
            errors.append(f"Vue SFC in legacy frontend: {path.relative_to(ROOT)}")

    rfc = ROOT / "docs" / "architecture" / "vue3-adapter-rfc.md"
    agents = ROOT / "AGENTS.md"
    if not rfc.is_file():
        errors.append("missing docs/architecture/vue3-adapter-rfc.md")
    if "子域隔离" not in agents.read_text(encoding="utf-8"):
        errors.append("AGENTS.md missing frontend subdomain policy")
    if "ARCHITECTURE.json" not in agents.read_text(encoding="utf-8"):
        errors.append("AGENTS.md missing frontend architecture governance link")

    if errors:
        for error in errors:
            print(f"frontend-boundary: {error}", file=sys.stderr)
        return 1
    print("FRONTEND_BOUNDARY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
