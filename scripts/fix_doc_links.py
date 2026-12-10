"""M1: replace dead relative Markdown links with their link text.

Keeps the prose, removes the broken target. Code fences and external URLs are
left untouched. Run with --write; without it, only counts.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")


def _fix_line(line: str, base: Path) -> tuple[str, int]:
    def repl(match: re.Match[str]) -> str:
        label, raw = match.group(1), match.group(2)
        target = raw.split("#", 1)[0].strip().strip("<>")
        if not target or target.startswith(("http://", "https://", "mailto:", "tel:", "#")):
            return match.group(0)
        if (base / target).resolve().exists():
            return match.group(0)
        return label
    return LINK.sub(repl, line), 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = [ROOT / "README.md", ROOT / "README.zh-CN.md", ROOT / "AGENTS.md"]
    files += list((ROOT / "docs").rglob("*.md"))
    changed = 0
    for md in files:
        if not md.exists():
            continue
        lines = md.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
        out, in_code = [], False
        for line in lines:
            if line.strip().startswith("```"):
                in_code = not in_code
                out.append(line)
                continue
            if in_code:
                out.append(line)
                continue
            new, _ = _fix_line(line, md.parent)
            if new != line:
                changed += 1
            out.append(new)
        if args.write and "".join(out) != "".join(lines):
            md.write_text("".join(out), encoding="utf-8", newline="\n")
    print(f"dead links replaced: {changed}")
    if args.check and changed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
