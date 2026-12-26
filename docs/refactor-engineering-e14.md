# Refactor: E14 STRIDE / OWASP LLM Systematic Review

[OVERWRITE_ALLOW]

## Why

The existing A0 authorization threat model focused on authentication,
authorization, approval and actor policy. S4 was a release red-team audit.
Neither alone provided STRIDE coverage across core assets or OWASP LLM Top 10
coverage with owners, mitigations and verification.

## Implementation

```text
services/security/threat_model.py
  ASSETS / STRIDE / OWASP_LLM
  Threat validation
  default_threats (12 threats)
  coverage / report / render_markdown

docs/security/STRIDE-OWASP-LLM-Threat-Model.md

tests/test_ts_agent_threat_model.py
  coverage of STRIDE/OWASP/assets
  owner/mitigation/verification required
  markdown includes controls
  open high-risk and duplicate IDs rejected
```

## Relationship to prior work

```text
A0: authorization threat model, preserved as-is
A6: agent/tool/plugin actor policy
E8: prompt injection + secret boundary controls referenced as mitigation
E3/E5/E7/E9/E12/E13: execution, retry, skill, quota, knowledge, release controls
```
