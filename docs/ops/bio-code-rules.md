# BioCodeRules v0 (C6)

`code_rag.bio_rules.evaluate_bio_rules()` evaluates package facts and returns
machine-readable PASS / FAIL / N/A results with evidence.

```python
from code_rag.bio_rules import evaluate_bio_rules

result = evaluate_bio_rules(profile)
result["status"]    # passed | failed
result["blocking"]  # required rule ids that failed
```

## Rules

```text
manifest.present       required
version.declared       required
public_api.declared    required
environment.locked     required
tests.present          required
license.declared       required
sbom.declared          optional
data_contract.declared N/A in PackageProfile v0
security.scan          optional; N/A unless findings are supplied
```

## Refactor integration

`RefactorPlan` includes:

```text
rule_gate: {status, blocking}
rules:     full rule results with evidence
```

A failed required rule appears in `rule_gate.blocking`; the plan remains a
plan and is not applied automatically.

## Boundaries

```text
no LLM
no file writes
no sandbox execution
data contracts and security scan are not inferred in v0
```
