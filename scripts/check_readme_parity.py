#!/usr/bin/env python3
"""Check that README.md and README.zh-CN.md reference the same images."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")


def _logical(ref: str) -> str:
    # Allow locale-specific images: foo-en.png / foo-zh.png and foo.png are the same slot.
    if ref.endswith(("-en.png", "-zh.png")):
        return ref[:-7] + ".png"
    return ref


def refs(path: Path) -> set[str]:
    return {_logical(m.group(1)) for m in IMAGE.finditer(path.read_text(encoding="utf-8"))}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()
    root = Path(args.root)
    en = refs(root / "README.md")
    zh = refs(root / "README.zh-CN.md")
    missing_zh = sorted(en - zh)
    missing_en = sorted(zh - en)
    if missing_zh or missing_en:
        print("README image parity FAILED")
        for item in missing_zh:
            print(f"  missing in README.zh-CN.md: {item}")
        for item in missing_en:
            print(f"  missing in README.md: {item}")
        return 1
    print(f"README image parity OK ({len(en)} image(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
