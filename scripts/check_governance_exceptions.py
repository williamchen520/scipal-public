#!/usr/bin/env python3
"""Validate governance exception structure, uniqueness and PR ordering."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "GOVERNANCE-EXCEPTIONS.md"
HEADING = re.compile(r"^## (\d{4}-\d{2}-\d{2}) — PR #(\d+) (.+)$", re.MULTILINE)
REQUIRED = (
    "base:", "approved_by:", "merge_method:", "reason:",
    "local_evidence:", "accepted_by_human: true",
)


def main() -> int:
    text = PATH.read_text(encoding="utf-8")
    matches = list(HEADING.finditer(text))
    errors: list[str] = []
    if not matches:
        print("ERROR no PR sections found")
        return 1
    numbers: list[int] = []
    for index, match in enumerate(matches):
        head = match.group(0)
        number = int(match.group(2))
        numbers.append(number)
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        section = text[start:end]
        if f"PR: #{number}" not in section:
            errors.append(f"{head}: body PR number does not match")
        for key in REQUIRED:
            if key not in section:
                errors.append(f"{head}: missing {key}")
        if "Follow-up:" not in section:
            errors.append(f"{head}: missing Follow-up:")
    for number, count in sorted((n, numbers.count(n)) for n in set(numbers)):
        if count > 1:
            errors.append(f"duplicate PR #{number} ({count} entries)")
    for previous, current in zip(numbers, numbers[1:]):
        if current < previous:
            errors.append(f"PR #{current} appears after PR #{previous}")
    if errors:
        for error in errors:
            print(f"ERROR {error}")
        print(f"GOVERNANCE_EXCEPTIONS_FAILED errors={len(errors)}")
        return 1
    print(f"GOVERNANCE_EXCEPTIONS_OK sections={len(numbers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
