# Module Audit Reconciliation — 2026-12-25

Source audit: `SciPal-模块审计-2026-12-23.md`

The source audit was based on an earlier mirror revision. The remediation plan
(`docs/plans/2026-12-24-module-audit-remediation-plan.md`) has since reconciled
the repository state.

## Current verified metrics

```text
production_lines   121512
modules            682
internal_imports   1366
cycles             0
parse_errors       0
api endpoints      456
route rules        470
tests              2892 (skipped=0)
```

## Resolved audit items

```text
BOM blind spots: all removed; parse_errors=0
parse_errors gate: export_code_graph --check now fails on parse errors
bio computed evidence: metrics + output artifacts aggregated at finalize
bio boundary guard: runtime/agent/route/experiment surfaces now scanned
scanpy worker: resolves contract from planned_json
capability manifest: 19 entries with resolvable falsify cases
docs_rag: Markdown, PDF, HTML, and URL ingestion
bio reference surface: converged into services/agents/builtin_agents
eval/hero: expanded from 2 to 10 deterministic cases
bio routes: split into 5 route modules, endpoint contract unchanged
bio incident/step cycle: removed (cycles 7 -> 6)
thin services: regression coverage added
images: 93.2MB of paper figures moved out of Git to local data/images
indexes: removed empty directory
scripts: navigation guide added; root collector scripts archived/deleted
```

## Recalculated audit corrections

```text
The audit's 11 BOM production modules were accurate, but 41 Python BOMs
existed across the repository; all were removed.

The earlier 729 modules / 129302 lines and the stale baseline values no longer
describe the current tree. Current generated values are listed above.

The audit's artifact_refs location was corrected: steps carry metrics_json,
while checkpoints carry artifact_refs.
```

## Remaining known debt

```text
6 import cycles remain outside the Bio incident/step pair.
14 capability entries still lack SDD references.
Capabilities with no falsify entry are now validator warnings.
```
