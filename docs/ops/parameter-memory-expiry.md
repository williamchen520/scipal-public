# Parameter Memory Hints and Expiry

## Hints

`parameter_memory_hints()` supports filtering and deterministic ordering:

```text
outcome: success / failure / unknown
sort_by: created_at / outcome
order:   asc / desc
```

Example:

```text
parameter_memory_hints(
    workspace_id, tool_id, dataset_id, ["min_genes"],
    outcome="success", sort_by="outcome", order="desc",
)
```

Hints remain advisory. They are recorded in `planned_json` for auditing and
shown in the audit UI, but do not automatically choose or override parameters
for a run.

## Expiry sweeper

`scripts/sweep_parameter_memory.py` marks active memories with `expires_at <=
now()` as `expired` and writes `code.parameter_memory.expired` audit events.

```powershell
python scripts/sweep_parameter_memory.py --limit 100
```

Run it from the deployment scheduler. The sweeper is idempotent for already
expired memories; invalidated records are untouched.
