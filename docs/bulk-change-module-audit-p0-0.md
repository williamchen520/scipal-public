# Bulk change: module-audit P0-0 BOM cleanup

[BULK_CHANGE_APPROVED]

## Approval

Human approved the ordered module-audit remediation plan and its P0-0 scope:
remove BOM parse blind spots, rebuild code graph, enforce parse_errors=0, and
recalibrate baselines.

## Scope

41 Python files had UTF-8 BOM removed; code graph and baseline artifacts were
regenerated. No runtime behavior was changed.
