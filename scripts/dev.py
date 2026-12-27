#!/usr/bin/env python3
"""One-command developer setup and maintenance helpers."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / "venv_sciPal_py312"
API_HEALTH = os.environ.get("SCIPAL_BASE_URL", "http://127.0.0.1:5000").rstrip("/") + "/api/health"
WEB_URL = "http://127.0.0.1:5173"


def _run(
    args: list[str],
    *,
    python: str | Path | None = None,
    cwd: Path = ROOT,
) -> int:
    return subprocess.run([str(python or sys.executable), *args], cwd=cwd).returncode


def _run_native(args: list[str], *, cwd: Path = ROOT) -> int:
    return subprocess.run([str(item) for item in args], cwd=cwd).returncode


def _healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            return 200 <= response.status < 500
    except Exception:  # noqa: BLE001 - status probe
        return False


def _npm() -> str | None:
    if os.name == "nt":
        return shutil.which("npm.cmd") or shutil.which("npm")
    return shutil.which("npm")


def _venv_python() -> Path:
    scripts = "Scripts" if os.name == "nt" else "bin"
    executable = "python.exe" if os.name == "nt" else "python"
    return VENV / scripts / executable


def ensure_venv() -> Path | None:
    target = _venv_python()
    if target.exists():
        return target
    print(f"creating virtual environment at {VENV}")
    if _run(["-m", "venv", str(VENV)]):
        print("failed to create the virtual environment", file=sys.stderr)
        return None
    return target if target.exists() else None


def ensure_web_dependencies() -> int:
    if (ROOT / "web" / "node_modules").is_dir():
        return 0
    npm = _npm()
    if not npm:
        print(
            "web dependencies are missing and npm was not found; "
            "install Node.js or run with --skip-web-install",
            file=sys.stderr,
        )
        return 1
    print("installing web dependencies (npm ci)")
    return _run_native([npm, "ci"], cwd=ROOT / "web")


def bootstrap(*, install: bool = True, web: bool = True) -> int:
    python = ensure_venv()
    if python is None:
        return 1
    if install:
        print("installing requirements from requirements.txt")
        if _run(
            ["-m", "pip", "install", "-r", str(ROOT / "requirements.txt")],
            python=python,
        ):
            return 1
    else:
        print("skipping dependency installation (--skip-install)")
    if web:
        if ensure_web_dependencies():
            return 1
    else:
        print("skipping web dependency installation (--skip-web-install)")
    if not (ROOT / ".env").is_file():
        print("no .env found; creating from .env.example")
        if _run(["scripts/bootstrap_personal.py", "--init"], python=python):
            return 1
    else:
        print(".env already exists; leaving it unchanged")
    if _run(["scripts/bootstrap_personal.py", "--doctor"], python=python):
        return 1
    if _run(["scripts/bootstrap_personal.py", "--smoke"], python=python):
        return 1
    print("DEV_BOOTSTRAP_OK")
    print("next: configure the database DSNs in .env, then run scripts/dev.py refresh")
    return 0


def up(*, install: bool = True, web: bool = True) -> int:
    if bootstrap(install=install, web=web):
        return 1
    python = ensure_venv()
    if python is None:
        return 1
    if not _healthy(API_HEALTH):
        print("starting SciPal API via watchdog")
        if _run(["scripts/sciPal_watchdog.py", "--once"], python=python):
            return 1
    if not _healthy(API_HEALTH):
        print("SciPal API is not healthy; check .env and the database", file=sys.stderr)
        return 1
    print(f"API: {API_HEALTH[:-len('/api/health')]}")
    if not web:
        return 0
    if _healthy(WEB_URL):
        print(f"Web already running: {WEB_URL}")
        return 0
    npm = _npm()
    if not npm:
        print("npm was not found; cannot start the web dev server", file=sys.stderr)
        return 1
    print("starting web dev server")
    process = subprocess.Popen(
        [npm, "run", "dev", "--", "--host", "127.0.0.1"],
        cwd=ROOT / "web",
    )
    try:
        deadline = time.time() + 60
        while time.time() < deadline:
            if process.poll() is not None:
                print("web dev server exited", file=sys.stderr)
                return process.returncode or 1
            if _healthy(WEB_URL):
                print(f"Web: {WEB_URL}")
                break
            time.sleep(1)
        else:
            print("web dev server did not become healthy within 60s", file=sys.stderr)
            process.terminate()
            return 1
        process.wait()
    except KeyboardInterrupt:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
    return 0


def status() -> int:
    checks = (
        ("venv", _venv_python().is_file()),
        (".env", (ROOT / ".env").is_file()),
        ("api", _healthy(API_HEALTH)),
        ("web", _healthy(WEB_URL)),
    )
    for name, ok in checks:
        print(f"{'OK' if ok else 'MISSING'} {name}")
    print(f"api_url={API_HEALTH[:-len('/api/health')]}")
    print(f"web_url={WEB_URL}")
    return 0 if all(ok for _, ok in checks) else 1


def refresh() -> int:
    return _run(["scripts/refresh_generated_artifacts.py"])


def openapi() -> int:
    return _run(["scripts/export_openapi.py", "--write"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("bootstrap")
    bootstrap_parser = sub.choices["bootstrap"]
    bootstrap_parser.add_argument(
        "--skip-install", action="store_true",
        help="do not install requirements.txt (useful when the environment is already prepared)",
    )
    bootstrap_parser.add_argument(
        "--skip-web-install", action="store_true",
        help="do not install web/node_modules for the Vue workbench",
    )
    up_parser = sub.add_parser("up")
    up_parser.add_argument(
        "--skip-install", action="store_true",
        help="do not install requirements.txt (useful when the environment is already prepared)",
    )
    up_parser.add_argument(
        "--skip-web-install", action="store_true",
        help="do not install web/node_modules for the Vue workbench",
    )
    up_parser.add_argument(
        "--no-web", action="store_true",
        help="start only the API, not the Vite dev server",
    )
    sub.add_parser("status")
    sub.add_parser("refresh")
    sub.add_parser("openapi")
    args = parser.parse_args(argv)
    if args.command == "bootstrap":
        return bootstrap(
            install=not args.skip_install,
            web=not args.skip_web_install,
        )
    if args.command == "up":
        return up(
            install=not args.skip_install,
            web=not (args.skip_web_install or args.no_web),
        )
    if args.command == "status":
        return status()
    if args.command == "refresh":
        return refresh()
    return openapi()


if __name__ == "__main__":
    raise SystemExit(main())
