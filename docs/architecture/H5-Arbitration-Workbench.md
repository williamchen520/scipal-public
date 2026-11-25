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

## Receiver example

`scripts/h5_webhook_receiver.py` is a reference receiver:

```powershell
$env:SCIPAL_H5_DIGEST_WEBHOOK_SECRET="testsecret"
python scripts/h5_webhook_receiver.py --port 8787 --log logs/h5_webhook_received.jsonl
```

It enforces the timestamp window, verifies HMAC, deduplicates on delivery id,
and appends received counts to the log.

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
