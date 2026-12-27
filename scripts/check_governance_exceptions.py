#!/usr/bin/env python3
"""Validate governance exception structure, uniqueness, PR ordering and policy."""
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
LEGACY_ACTIONS_REASON_MAX_PR = 2214
LEGACY_ACTIONS_REASON_TERMS = (
    "billing", "quota", "额度", "spend", "actions minutes", "runner quota",
)


def _uses_actions_infrastructure_reason(section: str) -> bool:
    lower = section.lower()
    if "github actions" not in lower:
        return False
    return any(term in lower for term in LEGACY_ACTIONS_REASON_TERMS)


def validate_text(
    text: str,
    *,
    legacy_actions_reason_max_pr: int = LEGACY_ACTIONS_REASON_MAX_PR,
) -> tuple[list[int], list[str]]:
    matches = list(HEADING.finditer(text))
    errors: list[str] = []
    numbers: list[int] = []
    if not matches:
        return numbers, ["no PR sections found"]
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
        if number > legacy_actions_reason_max_pr and _uses_actions_infrastructure_reason(section):
            errors.append(
                f"{head}: GitHub Actions quota/billing is not an accepted exception reason "
                f"after PR #{legacy_actions_reason_max_pr}"
            )
    for number, count in sorted((n, numbers.count(n)) for n in set(numbers)):
        if count > 1:
            errors.append(f"duplicate PR #{number} ({count} entries)")
    for previous, current in zip(numbers, numbers[1:]):
        if current < previous:
            errors.append(f"PR #{current} appears after PR #{previous}")
    return numbers, errors


def main() -> int:
    text = PATH.read_text(encoding="utf-8")
    numbers, errors = validate_text(text)
    if errors:
        for error in errors:
            print(f"ERROR {error}")
        print(f"GOVERNANCE_EXCEPTIONS_FAILED errors={len(errors)}")
        return 1
    print(f"GOVERNANCE_EXCEPTIONS_OK sections={len(numbers)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
