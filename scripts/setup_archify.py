#!/usr/bin/env python3
"""Prepare the pinned Archify checkout for the optional pilot."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_archify import ARCHIFY_COMMIT  # noqa: E402

ARCHIFY_URL = "https://github.com/tt-a1i/archify.git"


def _git_head(path: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _run(command: list[str]) -> None:
    subprocess.run(command, check=True, capture_output=True, text=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", default=str(ROOT / "third_party" / "archify"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    dest = Path(args.dest).resolve()

    if dest == ROOT or dest == Path.home():
        print("ARCHIFY_SETUP_REFUSED destination is protected", file=sys.stderr)
        return 2
    current = _git_head(dest)
    if current == ARCHIFY_COMMIT:
        print(f"ARCHIFY_READY path={dest} commit={current}")
        return 0
    if dest.exists():
        if not args.force:
            print(
                f"ARCHIFY_SETUP_EXISTS {dest} is not at {ARCHIFY_COMMIT}; use --force",
                file=sys.stderr,
            )
            return 1
        shutil.rmtree(dest)
    try:
        dest.mkdir(parents=True, exist_ok=True)
        _run(["git", "init", "-q", str(dest)])
        _run(["git", "-C", str(dest), "remote", "add", "origin", ARCHIFY_URL])
        _run(["git", "-C", str(dest), "fetch", "--depth", "1", "origin", ARCHIFY_COMMIT])
        _run(["git", "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"])
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"ARCHIFY_SETUP_FAILED {exc}", file=sys.stderr)
        return 2
    current = _git_head(dest)
    if current != ARCHIFY_COMMIT:
        print(f"ARCHIFY_SETUP_MISMATCH expected={ARCHIFY_COMMIT} actual={current}",
              file=sys.stderr)
        return 2
    print(f"ARCHIFY_READY path={dest} commit={current}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
