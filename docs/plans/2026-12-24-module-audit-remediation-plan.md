# Module Audit Remediation Plan

Date: 2026-12-24
Baseline revision: `c8a0929d`
Source audit: `SciPal-模块审计-2026-12-23.md`

## Purpose

This plan converts the read-only module audit into an ordered remediation
program. The audit's structural findings are retained; stale repository-wide
metrics and already-completed cleanup items are handled separately in the
audit document itself.

## Ordered Work Queue

| Phase | Priority | Scope | Required action | Acceptance | Status |
|---|---|---|---:|---|---|
| P0-0 | Critical | BOMs, code graph, baselines | Remove UTF-8 BOMs from all Python files; rebuild code graph; make `export_code_graph.py --check` fail on parse errors; recalibrate `baselines.json` | `parse_errors = 0`; all generated artifacts current; baseline check passes | DONE |
| P0-1 | Critical | Bio computed evidence | Aggregate `bio_run_steps.metrics_json` and output/result `artifact_refs` in `_finalize_run_if_complete` before emitting completion | A completed stepwise run can attach computed evidence without `metric_not_found`/`artifact_required` | DONE |
| P0-2 | Critical | Bio boundary guards | Extend boundary checks from `agent_plugins/bio` to runtime, agent, route, and experiment bio surfaces | Guard detects violations in real Bio runtime paths, not only the empty plugin surface | DONE |
| P1-1 | High | Scanpy worker | Resolve workflow contract from `planned_json` instead of hardcoded `pbmc3k_contract()` | Second tool contract can run without worker code changes | DONE |
| P1-2 | High | Capability manifests | Add executable falsification cases for registered capabilities, including claims/artifacts/bio | `falsify` non-empty and resolvable; claims/artifacts/bio covered | DONE |
| P1-3 | High | Docs RAG | Add PDF and web document ingestion to the docs RAG path | Source kinds beyond Markdown are ingested and indexed | DONE |
| P1-4 | High | Dual Bio surfaces | Move reference implementations to tests/examples or converge with runtime | One production Bio path remains | DONE |
| P1-5 | High | Golden evidence | Expand `eval/hero` from 2 cases to a meaningful verified set | At least the audit's target of 10-20 cases is tracked | DONE |
| P2-1 | Medium | Bio routing | Split `routes/bio.py` into case/run/step/tool/incident route modules while preserving the endpoint contract; break the bio incident/step cycle | Same endpoints; smaller modules; no cycle | DONE |
| P2-2 | Medium | Thin-test modules | Add minimal happy/failure tests for workflow/data/rag_control/experiments and other uncovered services | Each priority module has at least one passing and one failure test | DONE |
| P2-3 | Medium | Repository hygiene | Re-evaluate `images/`, empty `indexes/`, script navigation, and stale audit metrics | Size/cleanup targets tracked; audit table matches repository | DONE |

## P0-0 implementation details

The audit lists 11 BOM-affected production modules. The repository contains
additional BOMs in tests, scripts, and eval code. P0-0 removes all Python BOMs,
not only the module-map scope.

Sequence:

1. Remove UTF-8 BOM from every `.py` file.
2. Rebuild `docs/architecture/generated/*`.
3. Add parse-error failure to `scripts/export_code_graph.py --check`.
4. Run the arch guard baseline check; if the newly visible modules change
   metrics, record the reviewed baseline through the approved baseline flow.
5. Run focused tests and the full local merge gate.

## Guardrails

```text
No SQLite reintroduction: scripts/audit_sqlite.py stays at 0
No hidden parse errors: parse_errors must be 0
No silent baseline drift: check_baselines must run and pass
No benchmark claims without tests: every behavior change needs a test
```
