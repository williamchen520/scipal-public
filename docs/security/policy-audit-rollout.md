# Policy Audit & Staged Rollout — A7

`services/security/policy_audit.py` standardizes policy decision observability:

```text
record_policy_decision(layer, decision, action, resource,
                       actor_id, workspace_id, audit, path)
policy_metrics()
rollout_mode()
```

Audit event fields:

```text
aggregate_type=security
action=authorization_decision
result=allowed|denied
actor_id
reason
gate_status
rule_id=route|service
policy_version=authorization-a7
metadata: action, layer, rollout_mode, path
```

Metrics bucket:

```text
(layer, result, reason) -> count
total / allowed / denied
```

## Staged rollout

Environment flag:

```text
SCIPAL_AUTHZ_ROLLOUT_MODE=enforce   # default
SCIPAL_AUTHZ_ROLLOUT_MODE=shadow    # observe denials but do not block
```

Unknown values fail closed to `enforce` and report an error; there is no
implicit "off" mode or silent bypass. Route and service enforcement record
metrics for every decision and shadow denials are still audited.

## Persistence and shadow alerting (F3)

Persist decisions as JSONL when `SCIPAL_AUTHZ_METRICS_PATH` is configured:

```text
SCIPAL_AUTHZ_METRICS_PATH=logs/security/policy-decisions.jsonl
```

Each row includes timestamp, layer, result, reason, action, resource, actor,
workspace and rollout mode. Metrics expose:

```text
persisted_path
persisted_total
shadow_denials
alerts
```

Shadow alert settings:

```text
SCIPAL_AUTHZ_SHADOW_ALERT_THRESHOLD=1
SCIPAL_AUTHZ_SHADOW_ALERT_WINDOW_SECONDS=300
```

When the shadow denial count reaches the threshold, `policy_alerts()` reports
`authz_shadow_denials`, an error is logged, and an optional `SCIPAL_ALERT_WEBHOOK_URL`
receives a warning alert.
