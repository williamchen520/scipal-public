# H5 Arbitration Workbench

## Purpose

H5 is the human evidence arbitration loop for a formal claim whose evidence
contains both support and opposition.

```text
formal claim
  supports > 0 and opposes > 0
  -> first accept attempt opens a pending H5 ticket
  -> workbench resolves the ticket
  -> formal gate can pass only after resolution
```

## API

```text
GET  /api/arbitration/tickets
GET  /api/arbitration/tickets/<claim_id>
POST /api/arbitration/tickets/<claim_id>/action
```

Read endpoints are unauthenticated at the internal API layer.
The action endpoint requires:

```text
X-SCIPAL-Human-Action: <SCIPAL_HUMAN_ACTION_TOKEN>
```

## States

```text
none -> pending -> reviewing
reviewing -> accepted_main | accepted_side | rejected_rerun | disputed
disputed -> reviewing | rejected_rerun
accepted_main | accepted_side -> disputed
rejected_rerun -> reviewing
```

`pending`, `reviewing`, `disputed`, and `rejected_rerun` block formal accept.

## UI

```text
/arbitration.html
```

- digest strip: pending / reviewing / overdue / disputed
- overdue-first ordering
- list tickets with state filters
- overdue badge for pending/reviewing older than 24h
- open a claim by `claim_id`
- show claim text, status, scope
- side-by-side support / oppose evidence quotes
- evidence counts and per-paper relation
- reason templates
- perform human actions with a reason
- display append-only ticket events

The human action token is held in the browser session only; it is never written
to the database or repository.

## Boundary

```text
ticket lifecycle = claim_card_events event stream
ticket does not write claim decision directly
claim decision still goes through formal gate
```

## Webhook

Set `SCIPAL_H5_DIGEST_WEBHOOK` (or pass `--webhook-url`) to POST the digest
JSON after it is generated:

```powershell
$env:SCIPAL_H5_DIGEST_WEBHOOK="https://example/hook"
python scripts/arbitration_digest.py --format json
```

A non-2xx response fails the script. No webhook is sent when the variable is
empty.

## Signature and retries

```text
SCIPAL_H5_DIGEST_WEBHOOK_SECRET
X-SciPal-Signature: sha256=<hmac-sha256(body)>
--webhook-retries N
```

Retries use short exponential backoff. After all attempts fail the script exits
3, so the scheduled task reports failure.

## Replay protection

Every request includes:

```text
X-SciPal-Timestamp: <unix seconds>
X-SciPal-Signature: sha256=HMAC(secret, timestamp + "." + body)
```

Receivers should reject timestamps outside a short window (for example 5
minutes) and verify the signature before trusting the payload.

## In-app ingress

The primary ingress is a Flask route:

```text
POST /api/webhooks/h5-digest
```

It is exempt from the session auth hook and authenticates with the same
`X-SciPal-Timestamp` + `X-SciPal-Signature` (HMAC over `timestamp + "." + body`)
and `X-SciPal-Delivery-Id`. The secret is
`SCIPAL_H5_WEBHOOK_SECRET` (falls back to `SCIPAL_H5_DIGEST_WEBHOOK_SECRET`).

Deliveries are stored in:

```text
public.h5_webhook_delivery(delivery_id pk, received_at, generated_at, counts, payload)
```

Duplicate delivery ids are idempotent 204s. A missing secret returns 503.

## Standalone receiver retired

The old `scripts/h5_webhook_receiver.py` SQLite receiver has been removed. The
supported ingress is `POST /api/webhooks/h5-digest`; do not introduce a second
receiver or a second delivery store.

## Delivery log and idempotency

Every webhook attempt carries:

```text
X-SciPal-Delivery-Id: <stable id for all retries>
```

The script appends success/failure rows to
`logs/h5_webhook_deliveries.jsonl` (or `SCIPAL_H5_WEBHOOK_LOG`). Receivers can
deduplicate on the delivery id.

## Daily digest

```powershell
python scripts/arbitration_digest.py --format md
python scripts/arbitration_digest.py --format json --out logs/h5_digest.json
```

- `--fail-on-overdue` exits 2 when any ticket is overdue.
- H5 page has a matching `导出摘要` button.

Scheduled task (per-user, daily):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install_h5_digest_task.ps1 -Time 09:00
```

If Scheduled Task creation is unavailable, run `scripts/run_h5_digest.ps1` manually.
