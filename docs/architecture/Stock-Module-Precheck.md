# Stock Module Overwrite Precheck

Highest-priority preflight before modifying code in this repository.

## Tiers

```text
GREEN   new file, or no deleted lines
YELLOW  stock without tests, or <20% deleted
ORANGE  stock + tests, 20%-79% deleted
RED     stock + tests, >=80% deleted (full overwrite)
```

Default fail level is `orange`: YELLOW warns, ORANGE/RED blocks. Override with
`--fail-level` or `SCIPAL_PRECHECK_FAIL_LEVEL`.

Incremental diffs keep existing functions/interfaces and pass. New files pass.

## Policy

```text
SCIPAL_PRECHECK_FAIL_LEVEL=orange   # default
SCIPAL_PRECHECK_FAIL_LEVEL=red      # relax to full overwrite only
SCIPAL_PRECHECK_FAIL_LEVEL=yellow   # strict
```

Pre-write `--files` is advisory and never writes; `--staged` and `--base` are
the hard gates.

## Commands

Before writing:

```powershell
python scripts/precheck_stock_module.py --files services/example.py
```

At commit / CI:

```powershell
python scripts/precheck_stock_module.py --staged
python scripts/precheck_stock_module.py --base origin/dev
```

Print the precheck report before writing business code.

## Full overwrite approval

```text
1. stage docs/refactor-<topic>.md containing [OVERWRITE_ALLOW]
2. human reviews and says 批准覆盖
3. SCIPAL_OVERWRITE_ALLOW=1 git commit -m "... [OVERWRITE_ALLOW]"
```

The pre-commit hook creates a one-commit sentinel; commit-msg requires the
`[OVERWRITE_ALLOW]` tag and then removes it. The precheck remains deterministic:
it reads git history, tests imports, and diff stats only.
