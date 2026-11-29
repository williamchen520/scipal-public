"""HITL timeout policy (W3.2).

Policy only: this module does not change the queue or watch-cron. It makes the
default decision explicit so it can be wired later without ambiguity.
"""
from __future__ import annotations

RISK_LEVELS = {"low", "medium", "high"}
DEFAULT_TIMEOUT_DECISION = "reject"
QUEUE_PRIORITY = {"high": 0, "medium": 1, "low": 2}


def normalise_risk(risk: str) -> str:
    value = (risk or "").strip().lower()
    if value not in RISK_LEVELS:
        raise ValueError(f"unknown risk level: {risk!r}")
    return value


def may_preauthorize(risk: str) -> bool:
    """Only low-risk work may be pre-authorized; never auto-approved."""
    return normalise_risk(risk) == "low"


def timeout_decision(risk: str, *, age_seconds: float, sla_seconds: float) -> str:
    """After SLA, default to reject; never auto-approve."""
    normalise_risk(risk)
    if age_seconds < sla_seconds:
        return "wait"
    return DEFAULT_TIMEOUT_DECISION


def queue_priority(risk: str) -> int:
    return QUEUE_PRIORITY[normalise_risk(risk)]


def should_notify(risk: str, *, age_seconds: float, sla_seconds: float) -> bool:
    return age_seconds >= sla_seconds
