"""P0.7: run bootstrap + public demo from a clean tracked export."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
HEALTH_SCRIPT = """
from api_server_factory import AppConfig, create_app
app = create_app(AppConfig(strict_env=False, bootstrap_tenancy=False, load_plugins=False))
response = app.test_client().get("/api/health")
print(response.status_code)
raise SystemExit(0 if response.status_code == 200 else 1)
"""


def export_clean(dest: Path) -> int:
    archive = subprocess.run(
        ["git", "archive", "HEAD"], cwd=ROOT, check=True,
        stdout=subprocess.PIPE,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
        tar.extractall(dest, filter="data")
    return sum(1 for path in dest.rglob("*") if path.is_file())


def _run(command: list[str], cwd: Path) -> dict[str, Any]:
    proc = subprocess.run(
        command, cwd=cwd, text=True, capture_output=True,
        env={**os.environ, "PYTHONUTF8": "1"},
        timeout=120,
    )
    output = (proc.stdout + proc.stderr).strip()
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "tail": output[-500:],
    }


def run_smoke() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        files = export_clean(dest)
        python = sys.executable
        steps = {
            "config_template": _run([python, "scripts/config_template.py", "--check"], dest),
            "bootstrap_smoke": _run([python, "scripts/bootstrap_personal.py", "--smoke"], dest),
            "public_demo": _run([python, "scripts/public_demo.py"], dest),
            "flask_health": _run([python, "-c", HEALTH_SCRIPT], dest),
        }
    return {
        "ok": all(step["ok"] for step in steps.values()),
        "files": files,
        "steps": steps,
    }


def main() -> int:
    report = run_smoke()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
