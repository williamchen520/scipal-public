# Decision Trace (E15)

`services/runtime/decision_trace.py` defines `decision-trace/v1` for
explainable agent/plugin executions.

## Envelope

```text
trace_version = decision-trace/v1
trace_id
task_id / run_id / workspace_id
stage
created_at
steps[]
digest (sha256)
```

Each step:

```text
step_id
decision_type: tool_selection | backend_selection | parameter
               | approval | retry | policy | artifact | result
selected
alternatives[]
reason
source
evidence_refs[]
parameters{}
attributes{}
```

## Example interpretation

```text
tool_selection   retriever-bm25 selected over retriever-dense
parameter        query=mechanism from user_input with evidence E1
backend_selection local selected over nextflow
approval         human_required by approval_gate
result           succeeded after output schema validation
```

## Validation

```python
from services.runtime.decision_trace import (
    DecisionTraceBuilder, render_summary, validate_decision_trace,
)

builder = DecisionTraceBuilder(trace_id="trace_1", run_id="run_1")
builder.add_decision("tool_selection", "echo", reason="capability match")
trace = builder.build().as_dict()
assert validate_decision_trace(trace) == []
print(render_summary(trace))
```

`validate_decision_trace()` checks fields, decision types and digest. Changing
the trace after build produces `digest mismatch`.

## Automatic emission

`PluginRunner` now builds a trace for every plugin run and stores it on
`PluginRun.decision_trace`; it records tool selection, payload/config
parameter names, a result step and the trace digest. `PluginResult.decision_trace`
carries it through the orchestrator, and plugin audit metadata includes
`decision_trace_digest`.

The orchestrator also emits traces for failure, timeout, skipped,
retry-exhausted/succeeded-after-retry and cache/idempotency-hit results. Cache
hits preserve the original steps and append a `policy` step; failures and
timeouts append a `result` step with the failure reason.
Successful results with a human gate append an `approval` step, and successful
results carrying evidence append an `artifact` step with the evidence refs.

This is additive evidence; the audit event remains the durable authority.

## Secret boundary

Reasons are secret-redacted. Sensitive parameters are stored as
`[REDACTED]`; never pass raw keys, tokens or raw patient/sample content.
