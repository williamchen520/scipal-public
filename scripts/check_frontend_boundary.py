"""Frontend boundary guard: keep the Vue app and legacy pages separated."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
FRONTEND = ROOT / "frontend"
API_FETCH = re.compile(r"""fetch\(\s*["']/api/""")


def main() -> int:
    errors: list[str] = []
    if WEB.exists():
        for path in WEB.rglob("*.vue"):
            if "src" not in path.parts:
                errors.append(f"Vue SFC outside web/src: {path.relative_to(ROOT)}")
        for path in WEB.rglob("*"):
            if "node_modules" in path.parts:
                errors.append(f"node_modules must not be committed: {path.relative_to(ROOT)}")
                break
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

    if errors:
        for error in errors:
            print(f"frontend-boundary: {error}", file=sys.stderr)
        return 1
    print("FRONTEND_BOUNDARY_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
