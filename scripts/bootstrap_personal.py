"""P0.3: Personal bootstrap, doctor and offline smoke."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.config_template import (  # noqa: E402
    PLACEHOLDER_PREFIXES,
    REQUIRED_KEYS,
    check_template,
    parse_template,
    write_env,
)
from scripts.portability_audit import audit  # noqa: E402

REQUIRED_GENERATED_SECRETS = (
    "SCIPAL_SECRET_KEY",
    "SCIPAL_URL_SECRET",
    "SCIPAL_PSEUDONYM_KEY",
    "SCIPAL_AUDIT_HMAC_KEY",
)


def doctor(env_path: Path | None = None) -> dict[str, Any]:
    env_path = env_path or (ROOT / ".env")
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("python_3_11_plus", sys.version_info >= (3, 11), sys.version.split()[0])
    template_errors = check_template()
    add("env_template", not template_errors, "; ".join(template_errors))
    path_hits = audit()["absolute_path_hits"]
    add("portable_paths", not path_hits, ",".join(path_hits[:5]))
    exists = env_path.exists()
    add("env_file", exists, str(env_path))
    if exists:
        values = parse_template(env_path)
        missing = sorted(REQUIRED_KEYS - set(values))
        add("required_env", not missing, ",".join(missing))
        weak = [
            key for key in REQUIRED_GENERATED_SECRETS
            if not values.get(key) or values[key].startswith(PLACEHOLDER_PREFIXES)
        ]
        add("generated_secrets", not weak, ",".join(weak))
    return {"ok": all(item["ok"] for item in checks), "checks": checks}


def smoke() -> dict[str, Any]:
    from scripts.hpc_retry_smoke import run_smoke

    config_errors = check_template()
    path_hits = audit()["absolute_path_hits"]
    retry = run_smoke()
    checks = {
        "config_template": not config_errors,
        "portability_paths": not path_hits,
        "hpc_retry_smoke": bool(retry.get("ok")),
    }
    return {"ok": all(checks.values()), "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true", help="create .env from .env.example")
    parser.add_argument("--doctor", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--env", default="")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    target = Path(args.env) if args.env else (ROOT / ".env")
    if args.init:
        path = write_env(target, force=args.force)
        print(json.dumps({"ok": True, "wrote": str(path)}, ensure_ascii=False, indent=2))
        return 0
    report = smoke() if args.smoke else doctor(target)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
