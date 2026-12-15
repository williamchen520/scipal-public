"""K5.2: deterministic L1 sensitivity checks for candidate critical parameters."""

from __future__ import annotations

from typing import Any


class SensitivityError(ValueError):
    def __init__(self, message: str, code: str = "invalid_sensitivity") -> None:
        super().__init__(message)
        self.code = code


def _metrics(value: Any, name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise SensitivityError(f"{name} must be an object")
    return value


def _changed_keys(base: dict[str, Any], variant: dict[str, Any]) -> list[str]:
    keys = sorted(set(base) | set(variant))
    changed = []
    for key in keys:
        if key not in base or key not in variant:
            changed.append(key)
            continue
        left, right = base[key], variant[key]
        if isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool):
            if abs(float(left) - float(right)) > 1e-12:
                changed.append(key)
        elif left != right:
            changed.append(key)
    return changed


def normalize_sensitivity(payload: Any) -> list[dict[str, Any]]:
    """Validate and compute result_sensitive from baseline/variant metrics."""
    if payload in (None, "", []):
        return []
    items = [payload] if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise SensitivityError("sensitivity must be an object or list")
    result = []
    for item in items:
        if not isinstance(item, dict):
            raise SensitivityError("sensitivity item must be an object")
        parameter = str(item.get("parameter") or "").strip()
        if not parameter:
            raise SensitivityError("sensitivity parameter is required")
        baseline = _metrics(item.get("baseline_metrics"), "baseline_metrics")
        variant = _metrics(item.get("variant_metrics"), "variant_metrics")
        changed = _changed_keys(baseline, variant)
        result.append({
            "parameter": parameter,
            "baseline_value": item.get("baseline_value"),
            "variant_value": item.get("variant_value"),
            "baseline_metrics": baseline,
            "variant_metrics": variant,
            "changed_metrics": changed,
            "result_sensitive": bool(changed),
        })
    return result
