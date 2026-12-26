# Test Execution Baseline — T0

Date: 2026-12-25
Commit measured: `60b7f459`

## Baseline

```text
default tests          2793
skipped                  0
failures                 0
errors                   0
duration                 363.969s
peak process RSS         945.0 MB
Python                   3.12.10
Platform                 Windows-10-10.0.19045-SP0
logical CPUs             24
total memory             65440.3 MB
```

The full raw baseline is in `reports/test-baseline.json`.

## Slowest tests

| Test | Seconds |
|---|---:|
| test_clean_machine_smoke.CleanMachineSmokeTest.test_clean_export_runs_bootstrap_public_demo_and_health | 68.906 |
| test_guard_provenance.GuardProvenanceTests.test_lexicon_exposes_manifest | 43.934 |
| test_no_bare_except.NoBareExceptTests.test_no_bare_except_in_production | 24.399 |
| test_code_graph_bindings.BindingExtractionTests.test_repo_binding_map_has_plugin_surface | 15.708 |
| test_select_limit_audit.SelectLimitAuditTests.test_inventory_runs | 14.534 |
| test_bio_tool_release_routes.ToolReleaseRouteTest.test_create_release_requires_human_action | 10.340 |
| test_cross_schema_write_guard.CrossSchemaBaselineTest.test_repo_baseline_has_no_new_findings | 7.424 |
| test_api_wiring.ContractPilotTests.test_pilot_routes_return_envelopes | 7.236 |
| test_bio_report_routes.BioReportRouteTest.test_report_detail | 7.008 |
| test_api_wiring.ContractPilotTests.test_pilot_routes_do_not_leak_exception_text | 6.846 |

## Slowest modules

| Module | Tests | Seconds |
|---|---:|---:|
| test_clean_machine_smoke | 1 | 68.906 |
| test_guard_provenance | 2 | 43.936 |
| test_no_bare_except | 1 | 24.399 |
| test_tenancy_routes | 9 | 22.822 |
| test_experiments_access | 8 | 19.788 |
| test_api_wiring | 8 | 16.606 |
| test_code_graph_bindings | 2 | 15.729 |
| test_select_limit_audit | 2 | 14.539 |
| test_runs_routes | 5 | 13.235 |
| test_bio_tool_release_routes | 10 | 11.243 |

## Environment-gated inventory

```text
decorated entries                 64
hidden in default suite           62
active in default suite            2

hidden families
  env-pg                          59
  env-runtime                      1
  e2e                              1
  env-os                           1
```

The two active entries are currently satisfied by local fixtures:

```text
test_journal_optimizer.JournalOptimizerTests.test_real_pdf_title_extraction
test_source_records.SourceRecordTests.test_pmc_adapter
```

The 62 hidden entries are listed individually in
`reports/test-baseline.json`, including their file, class, test name,
condition, and inferred environment family.

## Observations

```text
The suite is dominated by a small number of repository-wide audit/smoke tests.
The largest single test is 68.9s; the next is 43.9s.
One env-pg run will need PostgreSQL isolation and its own concurrency policy.
The current run used 24 logical CPUs but executed tests sequentially.
Peak RSS was 945 MB; this is the starting point for memory budgeting.
```

## Reproduction

```bash
python scripts/test_baseline.py
```
