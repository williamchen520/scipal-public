# Refactor: E15 Plugin SDK Documentation and Decision Trace

[OVERWRITE_ALLOW]

## Why

Plugin authoring, lifecycle, execution, audit and context/handoff docs existed
across several ADR/architecture files, and audit events were not sufficient to
explain why a tool, backend, parameter or approval was chosen.

## Implementation

```text
services/runtime/decision_trace.py
  decision-trace/v1
  DecisionStep / DecisionTrace / DecisionTraceBuilder
  tool/backend/parameter/approval/retry/policy/artifact/result node types
  secret-redacted reasons and sensitive parameters
  digest validation + render_summary

docs/architecture/Plugin-SDK.md
docs/architecture/Decision-Trace.md
docs/examples/plugin-sdk/{manifest.yaml,port.json,adapter.py}
docs/examples/decision-trace.example.json

tests/test_plugin_infra.py
  trace builder and source explanation
  tamper/invalid decision validation
  digest detection
```

## Boundaries

```text
existing ADR / Plugin-Authoring / Plugin-Manifest docs remain authoritative
plugin SDK template is copied into plugins/ and remains candidate until reviewed
decision trace is additive evidence, not a replacement for audit
```
