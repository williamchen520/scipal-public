# STRIDE / OWASP LLM Threat Model (E14)

This review is additive to the A0 authorization threat model and the S4
red-team audit. It covers core SciPal assets, STRIDE categories and the OWASP
LLM Top 10 without treating E8 as a substitute for authorization modeling.

## Summary

```text
threats=12
stride=spoofing,tampering,repudiation,information_disclosure,denial_of_service,elevation_of_privilege
owasp=LLM01,LLM02,LLM03,LLM04,LLM05,LLM06,LLM07,LLM08,LLM09,LLM10
```

## Assets

```text
user_data / workspace_data / cluster_credentials / model_weights
skill_definitions / plugin_code / code_artifacts / approval_tokens
execution_devices / audit_log
```

## Threats and mitigations

| ID | Severity | STRIDE | OWASP | Owner | Mitigation | Verification |
|---|---|---|---|---|---|---|
| T01 | critical | spoofing | LLM01 | agent-platform | E8 prompt_guard: assess/block injection, wrap untrusted data, redact secrets | tests.test_ts_agent_provider |
| T02 | critical | information_disclosure | LLM02 | platform-security | E8 redaction + session redaction + TS Agent env allow boundary | tests.test_ts_agent_provider; tests.test_ts_agent_session_policy |
| T03 | high | tampering | LLM03 | plugin-governance | E2 lifecycle/dependency validation + E7 approved skill snapshot | tests.test_plugin_manifest_registry; tests.test_tool_inspection_memory |
| T04 | high | tampering | LLM04 | knowledge-governance | E12 repeated-source trigger + owner confirmation + provenance merge | tests.test_tool_inspection_memory |
| T05 | critical | elevation_of_privilege | LLM05 | agent-platform | code proposal gate, sandbox attestation, human approval, E3/E16 device contract | tests.test_code_proposal_gate; tests.test_site_contract_bridge |
| T06 | high | elevation_of_privilege | LLM06 | platform-security | A6 actor policy + E10 permission dimensions + A5 approval binding | tests.test_ts_agent_threat_model |
| T07 | high | information_disclosure | LLM07 | agent-platform | E8 injection detection + session payload redaction + bounded context anchors | tests.test_ts_agent_provider; tests.test_ts_agent_context |
| T08 | high | tampering | LLM08 | retrieval-security | untrusted_data delimiters + evidence refs + permission dimensions | tests.test_ts_agent_provider; tests.test_ts_agent_threat_model |
| T09 | high | repudiation | LLM09 | research-governance | evidence/citation validation, candidate review and audit records | tests.test_code_proposal_gate; tests.test_bio_incidents |
| T10 | high | denial_of_service | LLM10 | platform-operations | E5 retry/cache bounds + E9 project quotas and queue priority | tests.test_runtime_orchestrator; tests.test_tenant_lifecycle |
| T11 | high | repudiation | LLM05 | audit-governance | E1 analysis manifest hashes/signature + append-only audit lifecycle | tests.test_bio_run_workflow_contract; tests.test_audit_chain |
| T12 | high | tampering | LLM03 | release-operations | E13 bundle manifest sha256 verification and rollback backup plan | tests.test_bootstrap_personal |

## Review rules

```text
every critical/high threat has an owner, mitigation and verification
high/critical threats may not remain open
all six STRIDE categories and all ten OWASP LLM ids are covered
duplicate threat ids are invalid
```

Machine-readable source and reports: `services/security/threat_model.py`
(`default_threats()`, `coverage()`, `report()`, `render_markdown()`).
