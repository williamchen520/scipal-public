"""W6: BioCase Research / Regulated mode policy."""

from __future__ import annotations

from typing import Any

MODES = {"research", "regulated"}

POLICY = {
    "research": {
        "label": "Research",
        "description": "探索性研究；一次计划批准 + QC/报告人工签字。",
        "gates": ["plan", "qc", "report", "release"],
        "agent_may_approve": False,
    },
    "regulated": {
        "label": "Regulated",
        "description": "高保障模式；计划和结果需要更强的人工 gate。",
        "gates": ["plan", "data_site", "qc", "report", "release", "case_lock"],
        "agent_may_approve": False,
    },
}


def validate_mode(mode: Any) -> str:
    value = str(mode or "").strip().lower()
    if value not in MODES:
        raise ValueError("invalid mode")
    return value


def policy_for(mode: Any) -> dict[str, Any]:
    value = validate_mode(mode)
    return {"mode": value, **POLICY[value]}
