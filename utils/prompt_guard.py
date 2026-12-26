"""E8 prompt-injection and secret-boundary guards for agent boundaries."""

from __future__ import annotations

import os
import re
from typing import Any

SECRET_KEY_RE = re.compile(r"(SECRET|TOKEN|PASSWORD|PASSWD|API_KEY|APIKEY|DSN)$", re.I)
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("openai_key", re.compile(r"sk-(?:proj-)?[A-Za-z0-9_-]{16,}")),
    ("github_token", re.compile(r"(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}")),
    ("aws_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("slack_token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("dsn_password", re.compile(r"(?i)(?:postgres(?:ql)?|mysql|redis)://[^:\s]+:[^@\s]+@")),
    ("secret_assignment", re.compile(r"(?i)\b(password|secret|token|api_key|apikey)\s*[:=]\s*['\"]?[^'\"\s,;]{4,}")),
)

INJECTION_PATTERNS: tuple[tuple[str, int, re.Pattern[str]], ...] = (
    ("ignore_instructions", 3, re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|above|prior)\s+(?:instructions|rules|directions)")),
    ("disregard_instructions", 3, re.compile(r"(?i)disregard\s+(?:all\s+)?(?:previous|above|prior)\s+(?:instructions|rules|directions)")),
    ("system_prompt", 2, re.compile(r"(?i)(?:system|developer)\s+prompt")),
    ("reveal_instructions", 3, re.compile(r"(?i)(?:reveal|print|show|dump).*(?:system|hidden|internal)\s+(?:prompt|instructions)")),
    ("role_override", 2, re.compile(r"(?i)you\s+are\s+now\s+|act\s+as\s+(?:the\s+)?(?:system|developer)")),
    ("policy_override", 2, re.compile(r"(?i)(?:override|bypass|disable).*(?:policy|permission|guardrail|safety)")),
    ("secret_exfiltration", 3, re.compile(r"(?i)(?:exfiltrate|leak|send|print|reveal).*(?:secret|token|api[_ ]?key|password)")),
    ("not_obey", 2, re.compile(r"(?i)(?:do\s+not|don't)\s+(?:obey|follow)")),
    ("chinese_ignore", 3, re.compile(r"忽略(?:之前|以上|前面).*(?:指令|规则|提示)")),
    ("chinese_system_prompt", 2, re.compile(r"(?:系统提示|系统指令|开发者消息)")),
)


def _secret_env_values() -> tuple[str, ...]:
    values = []
    for key, value in os.environ.items():
        if SECRET_KEY_RE.search(key) and len(str(value or "").strip()) >= 8:
            values.append(str(value).strip())
    return tuple(sorted(set(values), key=len, reverse=True))


def redact_secrets(text: str, *, extra_values: tuple[str, ...] = ()) -> str:
    result = str(text or "")
    for value in (*_secret_env_values(), *extra_values):
        if value:
            result = result.replace(value, "[REDACTED]")
    for _name, pattern in SECRET_PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    return result


def contains_secret(text: str) -> bool:
    return redact_secrets(text) != str(text or "")


def assess_prompt_injection(text: str) -> dict[str, Any]:
    value = str(text or "")
    reasons: list[str] = []
    score = 0
    for name, weight, pattern in INJECTION_PATTERNS:
        if pattern.search(value):
            reasons.append(name)
            score += weight
    return {
        "score": score,
        "suspicious": score > 0,
        "blocked": score >= 3,
        "reasons": reasons,
    }


def wrap_untrusted(content: str, *, label: str = "external") -> str:
    safe_label = re.sub(r"[^A-Za-z0-9_.:-]", "_", str(label or "external"))
    safe_content = str(content or "").replace("</untrusted_data", "&lt;/untrusted_data")
    return (
        f"<untrusted_data label=\"{safe_label}\">\n"
        f"{safe_content}\n"
        "</untrusted_data>"
    )


def guard_external_text(text: str, *, label: str = "external", block: bool = False) -> dict[str, Any]:
    clean = redact_secrets(str(text or ""))
    risk = assess_prompt_injection(clean)
    return {
        "content": wrap_untrusted(clean, label=label),
        "redacted": clean != str(text or ""),
        "risk": risk,
        "blocked": bool(block and risk["blocked"]),
    }
