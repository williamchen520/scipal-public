"""E14 machine-readable STRIDE / OWASP LLM threat model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

STRIDE = (
    "spoofing",
    "tampering",
    "repudiation",
    "information_disclosure",
    "denial_of_service",
    "elevation_of_privilege",
)
OWASP_LLM = (
    "LLM01", "LLM02", "LLM03", "LLM04", "LLM05",
    "LLM06", "LLM07", "LLM08", "LLM09", "LLM10",
)
ASSETS = (
    "user_data", "workspace_data", "cluster_credentials", "model_weights",
    "skill_definitions", "plugin_code", "code_artifacts", "approval_tokens",
    "execution_devices", "audit_log",
)
SEVERITIES = ("critical", "high", "medium", "low")


class ThreatModelError(ValueError):
    def __init__(self, message: str, code: str = "invalid_threat_model") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Threat:
    threat_id: str
    title: str
    stride: str
    owasp: str
    assets: tuple[str, ...]
    severity: str
    owner: str
    mitigation: str
    verification: str
    status: str = "mitigated"
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.threat_id or not self.title:
            raise ThreatModelError("threat_id and title are required")
        if self.stride not in STRIDE:
            raise ThreatModelError(f"invalid STRIDE category: {self.stride!r}")
        if self.owasp not in OWASP_LLM:
            raise ThreatModelError(f"invalid OWASP LLM id: {self.owasp!r}")
        if any(asset not in ASSETS for asset in self.assets):
            raise ThreatModelError("threat references unknown asset")
        if self.severity not in SEVERITIES:
            raise ThreatModelError(f"invalid severity: {self.severity!r}")
        if not self.owner or not self.mitigation or not self.verification:
            raise ThreatModelError("owner, mitigation and verification are required")
        if self.status not in {"mitigated", "partial", "accepted", "open"}:
            raise ThreatModelError(f"invalid threat status: {self.status!r}")

    def as_dict(self) -> dict[str, Any]:
        return {
            "threat_id": self.threat_id,
            "title": self.title,
            "stride": self.stride,
            "owasp": self.owasp,
            "assets": list(self.assets),
            "severity": self.severity,
            "owner": self.owner,
            "mitigation": self.mitigation,
            "verification": self.verification,
            "status": self.status,
            "notes": self.notes,
        }


def default_threats() -> tuple[Threat, ...]:
    return (
        Threat(
            "T01", "Prompt injection through papers, evidence or context packs",
            "spoofing", "LLM01", ("user_data", "workspace_data"), "critical",
            "agent-platform", "E8 prompt_guard: assess/block injection, wrap untrusted data, redact secrets",
            "tests.test_ts_agent_provider",
        ),
        Threat(
            "T02", "Secret or raw-data leakage into provider sessions",
            "information_disclosure", "LLM02", ("user_data", "cluster_credentials", "approval_tokens"),
            "critical", "platform-security", "E8 redaction + session redaction + TS Agent env allow boundary",
            "tests.test_ts_agent_provider; tests.test_ts_agent_session_policy",
        ),
        Threat(
            "T03", "Malicious plugin or skill supply-chain version",
            "tampering", "LLM03", ("plugin_code", "skill_definitions"), "high",
            "plugin-governance", "E2 lifecycle/dependency validation + E7 approved skill snapshot",
            "tests.test_plugin_manifest_registry; tests.test_tool_inspection_memory",
        ),
        Threat(
            "T04", "Candidate knowledge poisoning before human confirmation",
            "tampering", "LLM04", ("skill_definitions", "workspace_data"), "high",
            "knowledge-governance", "E12 repeated-source trigger + owner confirmation + provenance merge",
            "tests.test_tool_inspection_memory",
        ),
        Threat(
            "T05", "Model output executed or written without validation",
            "elevation_of_privilege", "LLM05", ("code_artifacts", "execution_devices"), "critical",
            "agent-platform", "code proposal gate, sandbox attestation, human approval, E3/E16 device contract",
            "tests.test_code_proposal_gate; tests.test_site_contract_bridge",
        ),
        Threat(
            "T06", "Agent exceeds approved tool, compute or data authority",
            "elevation_of_privilege", "LLM06", ("execution_devices", "workspace_data"), "high",
            "platform-security", "A6 actor policy + E10 permission dimensions + A5 approval binding",
            "tests.test_ts_agent_threat_model",
        ),
        Threat(
            "T07", "System prompt or internal control text disclosure",
            "information_disclosure", "LLM07", ("workspace_data", "audit_log"), "high",
            "agent-platform", "E8 injection detection + session payload redaction + bounded context anchors",
            "tests.test_ts_agent_provider; tests.test_ts_agent_context",
        ),
        Threat(
            "T08", "Untrusted retrieval/embedding content drives privileged action",
            "tampering", "LLM08", ("workspace_data", "skill_definitions"), "high",
            "retrieval-security", "untrusted_data delimiters + evidence refs + permission dimensions",
            "tests.test_ts_agent_provider; tests.test_ts_agent_threat_model",
        ),
        Threat(
            "T09", "Unsupported claim or output accepted as knowledge",
            "repudiation", "LLM09", ("workspace_data", "audit_log"), "high",
            "research-governance", "evidence/citation validation, candidate review and audit records",
            "tests.test_code_proposal_gate; tests.test_bio_incidents",
        ),
        Threat(
            "T10", "Unbounded retries, queue growth or resource consumption",
            "denial_of_service", "LLM10", ("cluster_credentials", "execution_devices"), "high",
            "platform-operations", "E5 retry/cache bounds + E9 project quotas and queue priority",
            "tests.test_runtime_orchestrator; tests.test_tenant_lifecycle",
        ),
        Threat(
            "T11", "Approval or audit record altered after execution",
            "repudiation", "LLM05", ("approval_tokens", "audit_log", "code_artifacts"), "high",
            "audit-governance", "E1 analysis manifest hashes/signature + append-only audit lifecycle",
            "tests.test_bio_run_workflow_contract; tests.test_audit_chain",
        ),
        Threat(
            "T12", "Offline bundle tampered during transfer",
            "tampering", "LLM03", ("plugin_code", "model_weights"), "high",
            "release-operations", "E13 bundle manifest sha256 verification and rollback backup plan",
            "tests.test_bootstrap_personal",
        ),
    )


def validate_threats(threats: Iterable[Threat]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for threat in threats:
        if threat.threat_id in seen:
            errors.append(f"duplicate threat id: {threat.threat_id}")
        seen.add(threat.threat_id)
        if threat.severity in {"critical", "high"} and threat.status == "open":
            errors.append(f"high risk is open: {threat.threat_id}")
    return errors


def coverage(threats: Iterable[Threat] | None = None) -> dict[str, list[str]]:
    items = tuple(default_threats() if threats is None else threats)
    return {
        "stride": [name for name in STRIDE if any(t.stride == name for t in items)],
        "owasp": [name for name in OWASP_LLM if any(t.owasp == name for t in items)],
        "assets": [name for name in ASSETS if any(name in t.assets for t in items)],
    }


def report(threats: Iterable[Threat] | None = None) -> dict[str, Any]:
    items = tuple(default_threats() if threats is None else threats)
    statuses: dict[str, int] = {}
    severities: dict[str, int] = {}
    for threat in items:
        statuses[threat.status] = statuses.get(threat.status, 0) + 1
        severities[threat.severity] = severities.get(threat.severity, 0) + 1
    cov = coverage(items)
    return {
        "total": len(items),
        "by_status": statuses,
        "by_severity": severities,
        "coverage": cov,
        "missing_stride": [name for name in STRIDE if name not in cov["stride"]],
        "missing_owasp": [name for name in OWASP_LLM if name not in cov["owasp"]],
        "errors": validate_threats(items),
        "high_risk": [t.as_dict() for t in items if t.severity in {"critical", "high"}],
    }


def render_markdown(threats: Iterable[Threat] | None = None) -> str:
    items = tuple(default_threats() if threats is None else threats)
    lines = [
        "# STRIDE / OWASP LLM Threat Model (E14)",
        "",
        "## Summary",
        "",
        "```text",
        f"threats={len(items)}",
        f"stride={','.join(coverage(items)['stride'])}",
        f"owasp={','.join(coverage(items)['owasp'])}",
        "```",
        "",
        "## Threats",
        "",
        "| ID | Severity | STRIDE | OWASP | Owner | Mitigation | Verification |",
        "|---|---|---|---|---|---|---|",
    ]
    for threat in items:
        lines.append(
            f"| {threat.threat_id} | {threat.severity} | {threat.stride} | "
            f"{threat.owasp} | {threat.owner} | {threat.mitigation} | {threat.verification} |"
        )
    return "\n".join(lines) + "\n"
