# Bulk change: converge Bio reference agents into builtin adapters

[BULK_CHANGE_APPROVED]

## Approval

Human approved the module-audit remediation plan and continued through P1-4.
This change is a directory/package convergence and import-path update; runtime
execution logic is unchanged.

## Scope

Rename `services/agents/reference/` to `services/agents/builtin_agents/`,
update production, script, test, and architecture references, and regenerate
the architecture maps.
