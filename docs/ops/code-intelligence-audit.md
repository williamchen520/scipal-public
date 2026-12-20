# Code Intelligence Audit (C9)

`services.governance.code_audit` records Code Intelligence activity into the
existing v2 audit chain. Every event includes workspace, actor, snapshot and
digest evidence.

## Events

```text
code.analysis.completed       package profile / analysis evidence
code.graph.queried            tool, query, result count, evidence
code.refactor.plan.created    operation, affected files, tests, rule gate
code.compatibility.evaluated  API diff, tests, golden, verdict, promotable
code.review.decided           human actor, decision, reason, plan digest
```

## Functions

```python
record_code_analysis(...)
record_code_graph_query(...)
record_refactor_plan(...)
record_compatibility_gate(...)
record_code_review_decision(...)
```

## Traceability

```text
who:        actor_id
what:       aggregate_type / aggregate_id / object_digest
evidence:   evidence_refs + metadata snapshot/version
plan:       plan digest / operation / source / target
validation: API diff / test / golden summary / gate_status
approval:   code.review.decided + existing human.approval.* events
```

All writes use `append_audit` and preserve the existing hash chain.
