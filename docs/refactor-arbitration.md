# Refactor: legacy claim ticket write path

[OVERWRITE_ALLOW]

Phase D deliberately disables the legacy write path in `services/review/tickets.py`.

Reason:

```text
+ new tickets must write only arbitration.cases/events
+ claims.claim_card_events ticket:* is now read-only
+ transition() must not silently continue writing
```

Impact:

```text
transition() raises RuntimeError
read-only functions remain: get_ticket/list_tickets/state_from_events/can_transition
tests: tests/test_claim_tickets.py
```

Backup/guard:

```text
migration 088 adds claims.reject_legacy_ticket_event trigger
```
