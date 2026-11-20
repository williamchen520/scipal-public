# Alerting (design, not yet enabled)

> Status: **not implemented**. This document records the minimum active-alert
> contract so it is not mistaken for an existing capability.

## Current state

```text
logs:          docker compose logs
health:        /api/health
active push:   none
deployment telemetry: none
rollback_time_hours: null
```

`review_webhooks` is an application feature for review events. It is **not** a
system alert channel.

## Required alert channel

Use one outbound webhook (Slack / 钉钉 / 企业微信 / generic HTTP). Credentials
must come from the environment, never from the repository:

```text
SCIPAL_ALERT_WEBHOOK_URL
SCIPAL_ALERT_MIN_INTERVAL_SECONDS=300
```

The notifier must be fire-and-forget: an alert failure must never fail the
request path.

## Minimum rules

| Rule | Condition | Severity |
|---|---|---|
| 5xx spike | 5xx rate > 1% over 5 min | page |
| auth probing | 401/403 > 20/min from one IP | page |
| latency | `/api/evidence/search` P95 > 2s for 10 min | warn |
| queue stall | pending jobs > 100 or oldest > 10 min | page |
| backup age | latest successful backup > 26h | page |
| disk | data volume > 85% | warn |
| DB pool | waiting connections > 0 for 5 min | warn |

## Deduplication

```text
same rule + same target -> one alert per 5 min
recovery -> one recovery notice
```

## What this does not solve

```text
no automated mitigation
no incident history table
no on-call rotation
```

Those require an operator and a deployment event source; they are separate
from adding a webhook.
