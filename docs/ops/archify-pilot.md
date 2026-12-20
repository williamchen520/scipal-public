# Archify Code Analysis Pilot

## Status

```text
read-only pilot; not a production dependency
not yet a replacement for scripts/check_import_boundaries.py
```

## Pinned upstream

```text
repo:    https://github.com/tt-a1i/archify
commit:  fdca69ddb12499a0f1c9264f1857a8410bf3df49
module:  archify/modules/code-analysis
runtime: Node >= 18
license: code-analysis module MIT; root project Apache-2.0
parser:  Pyright 1.1.414 portions under MIT
```

The module is private in its upstream package (`private: true`) and is not
installed from npm. Use a checkout or a future vendored copy with its
`LICENSE` and `NOTICE` preserved.

## Setup

```powershell
python scripts/setup_archify.py
$env:ARCHIFY_ROOT = "D:\sciPal\third_party\archify"
python scripts/check_archify.py --json
```

`setup_archify.py` fetches the pinned commit into an ignored checkout and
verifies the resulting HEAD. Manual setup remains available:

```powershell
git clone https://github.com/tt-a1i/archify.git third_party/archify
git -C third_party/archify checkout fdca69ddb12499a0f1c9264f1857a8410bf3df49
$env:ARCHIFY_ROOT = "D:\sciPal\third_party\archify"
python scripts/check_archify.py --json
```

The adapter verifies the exact commit by default. Use `--allow-unpinned` only
for an explicit local experiment.

## Boundary mapping

`config/archify.config.json` maps SciPal's existing `RULES` from
`scripts/check_import_boundaries.py` to Archify `boundaries`:

```text
code_rag -> routes, services, api_server, build_db
services -> routes, api_server
routes -> api_server
build_db -> routes, api_server
```

Only Python files in the configured production roots are included:
`routes`, `services`, `code_rag`, `mcp_server`, `build_db`, `api_server.py`.

## Gate policy

```text
default: --fail-on error
baseline: config/archify-baseline.json
scope: current pilot boundary + coupling diagnostics
```

Boundary findings are `warning` severity in Archify, so `--fail-on error`
alone would not gate a layer violation. The pilot adapter explicitly fails
when any `architecture/boundary` finding exists, or when the SciPal parity
presence check disagrees, regardless of `--fail-on`.

The baseline started with two pre-existing coupling errors and is now empty
after the cycle-refactor follow-up:

```text
COUP-42ed4a1b22a8  coupling/cycle
COUP-28e2a3b1be3a  coupling/import-cycle
```

The refactor moved review-task helpers to `task_common` and made the pipeline
builtin adapters import their import-lane implementations lazily. Both cycles
are resolved; the pilot baseline remains in place for future reviewed entries.

## Pilot evidence observed

On the pinned run over 716 files:

```text
boundary findings: 0
SciPal check_import_boundaries violations: 0
findings summary: errors=0, warnings=147, info=286
```

The previous two error findings were the resolved coupling cycles. Warnings are
not promoted to a hard gate in this pilot.

## Boundaries

```text
Archify boundary config is opt-in and does not infer rules from a diagram
unresolved imports are ignored
test/generated roles are excluded by the analyzer
Python extraction is static; dynamic imports and runtime dispatch remain unknown
R / Nextflow are not covered by this pilot
```

Do not replace SciPal's canonical import boundary checker until boundary parity
is stable and the baseline has human review.

## Optional local CI

```powershell
$env:ARCHIFY_ROOT = "D:\sciPal\third_party\archify"
python scripts/local_ci.py --with-archify
```

This is explicitly opt-in; the default local CI gate does not require Node or an
Archify checkout.

## Optional audit event

```powershell
python scripts/check_archify.py `
  --workspace-id ws_demo `
  --actor maintainer
```

The adapter records `code.architecture.checked` through the existing audit
chain with boundary/parity/summary metadata plus Archify's analyzer version,
config digest, rule versions and coverage.

Every run also writes `<out>/archify-summary.json` with the same normalized
result, including `analysis` metadata and the boundary finding ids.
