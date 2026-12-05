"""B: fail-first regression check.

For a bugfix PR, the newly added tests must fail on the base commit.
Exit codes follow the repository convention: 0 normal, 1 hit/block, 2 error.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST_DEF = re.compile(r"^\+\s*def (test_[A-Za-z0-9_]+)\s*\(")


def new_tests(diff_text: str) -> list[tuple[str, str]]:
    """Return (test_file, test_name) from a unified git diff."""
    found: list[tuple[str, str]] = []
    current = ""
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:].strip()
        elif current.startswith("tests/") and (match := TEST_DEF.match(line)):
            found.append((current, match.group(1)))
    return found


def module_for(path: str) -> str:
    return path[:-3].replace("/", ".") if path.endswith(".py") else path


def run_at_base(base: str, tests: list[tuple[str, str]]) -> tuple[int, list[str]]:
    tmp = Path(tempfile.mkdtemp(prefix="fail-first-"))
    worktree = tmp / "wt"
    try:
        add = subprocess.run(
            ["git", "worktree", "add", "--detach", str(worktree), base],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        if add.returncode != 0:
            return 2, [f"worktree add failed: {add.stderr[-300:]}"]
        for test_file in sorted({path for path, _ in tests}):
            target = worktree / test_file
            target.parent.mkdir(parents=True, exist_ok=True)
            blob = subprocess.run(
                ["git", "show", f"HEAD:{test_file}"],
                cwd=ROOT, capture_output=True, text=True, timeout=60,
            )
            if blob.returncode != 0:
                return 2, [f"cannot read {test_file} from HEAD"]
            target.write_text(blob.stdout, encoding="utf-8")
        results = []
        for path, name in tests:
            module = module_for(path)
            proc = subprocess.run(
                [sys.executable, "-m", "unittest", f"{module}.{name}"],
                cwd=worktree, capture_output=True, text=True, timeout=180,
                env={**os.environ, "PYTHONPATH": str(worktree)},
            )
            results.append(f"{module}.{name} rc={proc.returncode}")
        if any("rc=0" not in item for item in results):
            return 0, results
        return 1, results
    except Exception as exc:  # noqa: BLE001
        return 2, [f"error: {type(exc).__name__}: {exc}"]
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree)],
            cwd=ROOT, capture_output=True, text=True,
        )
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="origin/dev")
    parser.add_argument("--label", default="")
    args = parser.parse_args()
    if args.label != "bugfix":
        print("skip: not a bugfix PR")
        return 0
    diff = subprocess.run(
        ["git", "diff", "--unified=0", f"{args.base}...HEAD", "--", "tests/"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    if diff.returncode != 0:
        print(f"error: git diff failed: {diff.stderr[-300:]}")
        return 2
    tests = new_tests(diff.stdout)
    if not tests:
        print("error: bugfix PR has no new test functions")
        return 2
    rc, results = run_at_base(args.base, tests)
    for line in results:
        print(line)
    print(f"fail-first: tests={len(tests)} rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
