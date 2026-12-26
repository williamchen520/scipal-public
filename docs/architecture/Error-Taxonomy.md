# Error Taxonomy and Recovery Boundary (E6)

`services/runtime/error_taxonomy.py` provides the common decision before
retry logic:

```text
transient   -> retryable=True,  recovery_action=retry
recoverable -> retryable=False, recovery_action=user_fix
fatal       -> retryable=False, recovery_action=block|manual_review
```

Exception mapping:

```text
Timeout/Connection/socket timeout        -> transient / retry
ValueError / TypeError / KeyError        -> recoverable / user_fix
PermissionError                          -> fatal / block
unknown_outcome                         -> fatal / manual_review
side_effect_conflict                    -> fatal / block
```

Code mapping uses explicit transient, recoverable and fatal term sets.
Unknown codes fail closed to fatal/manual review.

## Worker integration

`services/scheduler/retry.py` keeps its legacy class names for compatibility
but delegates classification to the unified taxonomy. The run worker records
`error_category` and `recovery_action` in retry/failure events while preserving
the existing `error_class` field.

The legacy `bio_incidents.classify_error` API remains a domain-specific
incident label adapter; E6 does not change its existing labels.
