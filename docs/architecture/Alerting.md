# Alerting

> Status: **partially implemented**. 5xx and 401/403 probes are wired to a
> generic webhook. Queue, backup, disk, and optional P95 checks live in
> `scripts/alert_health.py` and can be run by cron.

## Current state

```text
logs:          docker compose logs
health:        /api/health
active push:   5xx + 401/403 threshold (webhook)
deployment telemetry: none
rollback_time_hours: null
```

`review_webhooks` is an application feature for review events. It is **not** a
system alert channel.

## Enabled now

`services/observability/alerting.py` registers an `after_request` hook when
`SCIPAL_ALERT_WEBHOOK_URL` is set:

```text
rule       http_5xx
trigger    response.status_code >= 500
target     request path
severity   page

rule       auth_probe
trigger    >= SCIPAL_ALERT_AUTH_THRESHOLD 401/403 from one IP
target     ip:<sha256-prefix> (no raw IP)
severity   page
```

Delivery is fire-and-forget in a daemon thread. A webhook failure is logged and
never changes the HTTP response.

## Required alert channel

Use one outbound webhook (Slack / 钉钉 / 企业微信 / generic HTTP). Credentials
must come from the environment, never from the repository:

```text
SCIPAL_ALERT_WEBHOOK_URL
SCIPAL_ALERT_MIN_INTERVAL_SECONDS=300
```

The notifier must be fire-and-forget: an alert failure must never fail the
request path.

## Rules

| Rule | Condition | Severity | Status |
|---|---|---|
| 5xx spike | response >= 500, deduped per path | page | implemented |
| auth probing | >= 20 401/403 per 60s from one hashed IP | page | implemented |
| latency | `/api/evidence/search` P95 > 2s (`--p95`) | warn | optional |
| queue backlog | pending > 100 (`tasks` / `ingest_tasks`) | page | implemented |
| backup age | latest backup > 26h | page | implemented |
| disk | data volume > 85% | warn | implemented |
| DB pool | waiting connections > 0 for 5 min | warn | design |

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


## Health checks

Run every 5 minutes:

```bash
python scripts/alert_health.py
# optional latency probe:
python scripts/alert_health.py --p95
```

It uses the same `SCIPAL_ALERT_WEBHOOK_URL`; without a URL it only prints.
`--dry-run` prints without sending.


## Scheduling

Preferred: systemd timer (replace `/opt/scipal` with the deployment path and
`venv` with the actual virtualenv):

```bash
sudo cp deploy/systemd/scipal-alert-health.service /etc/systemd/system/
sudo cp deploy/systemd/scipal-alert-health.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now scipal-alert-health.timer
systemctl list-timers scipal-alert-health.timer
```

Fallback: loop runner:

```bash
SCIPAL_ALERT_INTERVAL_SECONDS=300 deploy/alert-health.sh
```

The timer runs every 5 minutes. It does not enable itself; installation is an
operator action.
