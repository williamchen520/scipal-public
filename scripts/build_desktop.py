#!/usr/bin/env python3
"""Build a PyInstaller POC for the PyWebView desktop shell."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build_command(
    *, name: str = "SciPalWorkbench", windowed: bool = True, remote: bool = False,
) -> list[str]:
    if remote:
        command = [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean",
            "--name", name,
            "--distpath", str(ROOT / "dist-desktop"),
            "--workpath", str(ROOT / "build-desktop"),
            "--specpath", str(ROOT / "build-desktop"),
            "--paths", str(ROOT),
        ]
        if windowed:
            command.insert(3, "--windowed")
        command.append(str(ROOT / "scripts" / "scipal_desktop_remote.py"))
        return command
    sep = os.pathsep
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--name", name,
        "--distpath", str(ROOT / "dist-desktop"),
        "--workpath", str(ROOT / "build-desktop"),
        "--specpath", str(ROOT / "build-desktop"),
        "--paths", str(ROOT),
        "--add-data", f"{ROOT / 'frontend'}{sep}frontend",
        "--add-data", f"{ROOT / 'web' / 'dist'}{sep}web/dist",
        "--collect-submodules", "routes",
        "--collect-submodules", "services",
        "--collect-submodules", "code_rag",
        "--collect-submodules", "plugins",
    ]
    if windowed:
        command.insert(3, "--windowed")
    command.append(str(ROOT / "scripts" / "scipal_desktop.py"))
    return command


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="")
    parser.add_argument("--remote", action="store_true",
                        help="build the thin remote-only client instead of a full backend")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-window", action="store_true")
    parser.add_argument("--zip", action="store_true", dest="zip_output")
    args = parser.parse_args(argv)

    name = args.name or ("SciPalRemote" if args.remote else "SciPalWorkbench")
    if not args.remote and not (ROOT / "web" / "dist" / "index.html").is_file():
        print("web/dist/index.html missing; run npm run build in web/", file=sys.stderr)
        return 2
    command = build_command(name=name, windowed=not args.no_window, remote=args.remote)
    if args.dry_run:
        print(" ".join(shlex.quote(part) for part in command))
        return 0
    if importlib.util.find_spec("PyInstaller") is None:
        print("PyInstaller is not installed; run: pip install -r requirements-desktop.txt", file=sys.stderr)
        return 2
    if importlib.util.find_spec("webview") is None:
        print("pywebview is not installed; run: pip install -r requirements-desktop.txt", file=sys.stderr)
        return 2
    result = subprocess.run(command, cwd=ROOT, check=False)
    if result.returncode == 0 and args.zip_output:
        archive = shutil.make_archive(
            str(ROOT / "dist-desktop" / name), "zip",
            root_dir=str(ROOT / "dist-desktop"), base_dir=name,
        )
        digest = hashlib.sha256(Path(archive).read_bytes()).hexdigest()
        checksum = Path(archive + ".sha256")
        checksum.write_text(f"{digest}  {Path(archive).name}\n", encoding="utf-8")
        print(f"SCIPAL_DESKTOP zip={archive}")
        print(f"SCIPAL_DESKTOP sha256={digest}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
