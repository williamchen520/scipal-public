# Bulk change: split Bio routes and break the incident/step cycle

[BULK_CHANGE_APPROVED]

## Approval

Human approved the module-audit remediation plan and continued through P2-1.

## Scope

Split `routes/bio.py` into the main Bio route module plus four route modules,
preserving the existing `bio.<handler>` endpoint contract, and remove the
`bio_incidents` -> `bio_steps` static import cycle through a registered
step-registry factory.
