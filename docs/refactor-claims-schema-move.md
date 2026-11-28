# Refactor: Claims schema move

[OVERWRITE_ALLOW]

## Why

M5b2a moves claim tables from `lib_ws_default` to `claims` to make ownership physical.

## Change

```text
deploy/sql/083_claims_schema_move.sql
  drop claims compatibility views
  move claim_cards / evidence / events
  grant app roles

services/db/tenant_pilot.py
  claims always resolves claims, lib_ws_default, public
```

## Behavior

```text
claim reads/writes unchanged through the claims schema
public.claim_* legacy tables remain untouched
proposal tables remain in lib_ws_default
```

## Rollback

```sql
ALTER TABLE claims.claim_cards SET SCHEMA lib_ws_default;
ALTER TABLE claims.claim_card_evidence SET SCHEMA lib_ws_default;
ALTER TABLE claims.claim_card_events SET SCHEMA lib_ws_default;
-- recreate claims views if needed
```
